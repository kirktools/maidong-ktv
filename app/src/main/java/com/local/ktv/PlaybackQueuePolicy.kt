package com.local.ktv

/**
 * 已点队列播放调度策略：
 * - 允许未下载完的歌曲直接进入已点队列并保留位置；
 * - 轮到播放时跳过尚未就绪的歌曲，优先播放队列中下一首已就绪的歌曲；
 * - 下载完成后若当前空闲或处于随机垫场播放，自动切播该已点歌曲。
 */
internal object PlaybackQueuePolicy {
    fun <T> nextPlayableSong(
        queue: List<T>,
        idOf: (T) -> String,
        isReady: (T) -> Boolean,
        excludeId: String? = null,
    ): T? = queue.firstOrNull { item ->
        val id = idOf(item)
        (excludeId == null || id != excludeId) && isReady(item)
    }

    fun <T> shouldAutoPlayCompleted(
        queue: List<T>,
        idOf: (T) -> String,
        completedId: String,
        currentSongId: String?,
        isRandomPlayback: Boolean,
    ): Boolean {
        if (queue.none { idOf(it) == completedId }) return false
        return currentSongId == null || isRandomPlayback
    }
}
