package com.local.ktv

import org.junit.Assert.*
import org.junit.Test

class PlaybackQueuePolicyTest {
    private data class Item(val id: String, val ready: Boolean)

    @Test fun skipsUnreadySongsAndPicksNextReadyWithoutMutatingQueue() {
        val queue = listOf(Item("a", false), Item("b", false), Item("c", true), Item("d", true))
        val picked = PlaybackQueuePolicy.nextPlayableSong(queue, { it.id }, { it.ready })
        assertEquals("c", picked?.id)
        assertEquals(listOf("a", "b", "c", "d"), queue.map { it.id })
    }

    @Test fun excludesSpecifiedSongWhenSearchingNextPlayable() {
        val queue = listOf(Item("a", true), Item("b", false), Item("c", true))
        val picked = PlaybackQueuePolicy.nextPlayableSong(queue, { it.id }, { it.ready }, excludeId = "a")
        assertEquals("c", picked?.id)
    }

    @Test fun returnsNullWhenAllQueuedSongsAreStillDownloading() {
        val queue = listOf(Item("a", false), Item("b", false))
        assertNull(PlaybackQueuePolicy.nextPlayableSong(queue, { it.id }, { it.ready }))
    }

    @Test fun autoPlaysCompletedQueuedSongOnlyWhenIdleOrRandomPlayback() {
        val queue = listOf(Item("a", true), Item("b", false))
        assertTrue(PlaybackQueuePolicy.shouldAutoPlayCompleted(queue, { it.id }, "a", null, false))
        assertTrue(PlaybackQueuePolicy.shouldAutoPlayCompleted(queue, { it.id }, "a", "rand", true))
        assertFalse(PlaybackQueuePolicy.shouldAutoPlayCompleted(queue, { it.id }, "a", "other", false))
        assertFalse(PlaybackQueuePolicy.shouldAutoPlayCompleted(queue, { it.id }, "not-in-queue", null, false))
    }
}
