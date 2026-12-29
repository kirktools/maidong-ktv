package com.local.ktv

import org.junit.Assert.*
import org.junit.Test
import java.io.IOException
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

class OrderedRangePrefetchTest {
    @Test fun enforcesSingleSongSingleReaderAndRetriesAfterBusy() {
        val budget = RangeBudget()
        assertEquals(1, RangeBudget.TOTAL)
        assertEquals(1, RangeBudget.PER_SONG)
        budget.song("a", { false }) {
            assertEquals(1, budget.limit())
            var attempts = 0
            val result = budget.request("a", { false }) {
                if (attempts++ == 0) throw MediaBusy()
                budget.limit()
            }
            assertEquals(1, result)
            assertEquals(2, attempts)
        }
        assertEquals(1, budget.limit())
    }

    @Test fun rateDropsOldSamplesAndReturnsToZero() {
        val rate = TransferRate()
        assertEquals(0L, rate.bytesPerSecond(0))
        rate.record(3000, 0)
        assertEquals(3000L, rate.bytesPerSecond(1_000_000_000L))
        rate.record(6000, 2_000_000_000L)
        assertEquals(2000L, rate.bytesPerSecond(3_000_000_000L))
        assertEquals(0L, rate.bytesPerSecond(5_000_000_000L))
    }

    @Test fun singleSongTransfersSequentiallyWithSingleReader() {
        val workers = Executors.newFixedThreadPool(2)
        val active = AtomicInteger()
        val peak = AtomicInteger()
        val commits = mutableListOf<Long>()
        try {
            OrderedRangePrefetch.transfer(0, 20, 1, workers, { false }, { start, _ ->
                val current = active.incrementAndGet()
                peak.updateAndGet { maxOf(it, current) }
                try { start } finally { active.decrementAndGet() }
            }, { start, _, data ->
                assertEquals(start, data)
                commits += start
            }, { RangeBudget.PER_SONG })
            assertEquals((0L until 20L).toList(), commits)
            assertEquals(1, peak.get())
        } finally { workers.shutdownNow() }
    }

    @Test fun failedRangeNeverCommitsLaterData() {
        val workers = Executors.newFixedThreadPool(2)
        val committed = mutableListOf<Long>()
        try {
            val failure = assertThrows(IOException::class.java) {
                OrderedRangePrefetch.transfer(0, 40, 10, workers, { false },
                    { start, _ -> if (start == 10L) throw IOException("network"); start },
                    { start, _, _ -> committed += start })
            }
            assertEquals("network", failure.message)
            assertEquals(listOf(0L), committed)
        } finally { workers.shutdownNow() }
    }

    @Test fun cancelAfterFirstCommitStopsAllFurtherCommits() {
        val workers = Executors.newFixedThreadPool(2)
        val cancelled = AtomicBoolean()
        val committed = mutableListOf<Long>()
        try {
            assertThrows(IOException::class.java) {
                OrderedRangePrefetch.transfer(0, 100, 10, workers, cancelled::get,
                    { start, _ -> start }, { start, _, _ -> committed += start; cancelled.set(true) })
            }
            assertEquals(listOf(0L), committed)
        } finally { workers.shutdownNow() }
    }

    @Test fun resumesFromExistingPrefixAndIncludesOneByteTail() {
        val workers = Executors.newFixedThreadPool(2)
        val spans = mutableListOf<Pair<Long, Long>>()
        try {
            OrderedRangePrefetch.transfer(63, 84, 10, workers, { false },
                { start, stop -> start to stop }, { start, stop, data ->
                    assertEquals(start to stop, data)
                    spans += data
                })
            assertEquals(listOf(63L to 73L, 73L to 83L, 83L to 84L), spans)
        } finally { workers.shutdownNow() }
    }

    @Test fun failedDiskWriteDoesNotCommitFollowingPrefetch() {
        val workers = Executors.newFixedThreadPool(2)
        val writes = AtomicInteger()
        try {
            assertThrows(IOException::class.java) {
                OrderedRangePrefetch.transfer(0, 30, 10, workers, { false },
                    { start, _ -> start }, { _, _, _ -> writes.incrementAndGet(); throw IOException("disk") })
            }
            assertEquals(1, writes.get())
        } finally { workers.shutdownNow() }
    }
    @Test fun twoSongsRunSeriallyWithOneReaderAndRetryWithoutMissingBytes() {
        val gate = RangeBudget()
        val jobs = Executors.newFixedThreadPool(2)
        val readers = Executors.newFixedThreadPool(2)
        val chunk = 2 * 1024 * 1024
        val busy = AtomicBoolean(true)
        val activeSongs = AtomicInteger()
        val peakSongs = AtomicInteger()
        val activeReaders = AtomicInteger()
        val peakReaders = AtomicInteger()
        try {
            val results = listOf(5407858L, 3119017L).map { size ->
                jobs.submit<Boolean> {
                    gate.song(size, { false }) {
                        val songCount = activeSongs.incrementAndGet()
                        peakSongs.updateAndGet { maxOf(it, songCount) }
                        try {
                            val digest = java.security.MessageDigest.getInstance("SHA-256")
                            val expected = java.security.MessageDigest.getInstance("SHA-256")
                            var written = 0L
                            OrderedRangePrefetch.transfer(0, size, chunk, readers, { false },
                                { start, stop ->
                                    gate.request(size, { false }) {
                                        val count = activeReaders.incrementAndGet()
                                        try {
                                            peakReaders.updateAndGet { maxOf(it, count) }
                                            if (start == 0L && busy.compareAndSet(true, false)) throw MediaBusy()
                                            check(count == 1)
                                            ByteArray((stop - start).toInt()) { ((start / chunk) + it).toByte() }
                                        } finally { activeReaders.decrementAndGet() }
                                    }
                                },
                                { start, stop, data ->
                                    check(start == written)
                                    digest.update(data)
                                    expected.update(ByteArray((stop - start).toInt()) { ((written / chunk) + it).toByte() })
                                    written = stop
                                }, gate::limit)
                            written == size && digest.digest().contentEquals(expected.digest())
                        } finally { activeSongs.decrementAndGet() }
                    }
                }
            }
            results.forEach { assertTrue(it.get(20, TimeUnit.SECONDS)) }
            assertEquals(1, peakSongs.get())
            assertEquals(1, peakReaders.get())
            assertFalse(busy.get())
        } finally {
            readers.shutdownNow()
            jobs.shutdownNow()
        }
    }
    @Test fun secondSongWaitsAndCancelledQueueEntryDoesNotStart() {
        val gate = RangeBudget()
        val pool = Executors.newSingleThreadExecutor()
        val waiting = CountDownLatch(1)
        try {
            val second = gate.song("first", { false }) {
                val pending = pool.submit<Int> {
                    gate.song("second", { waiting.countDown(); false }) { gate.limit() }
                }
                assertTrue(waiting.await(2, TimeUnit.SECONDS))
                assertFalse(pending.isDone)
                assertThrows(IOException::class.java) {
                    gate.song("cancelled", { true }) { fail("取消后不应启动") }
                }
                assertEquals(1, gate.limit())
                pending
            }
            assertEquals(1, second.get(2, TimeUnit.SECONDS))
        } finally { pool.shutdownNow() }
    }
}
