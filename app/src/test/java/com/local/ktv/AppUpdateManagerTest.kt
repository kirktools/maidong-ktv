package com.local.ktv

import org.junit.Assert.*
import org.junit.Test

class AppUpdateManagerTest {
    @Test fun usesKirktoolsGithubReleasesEndpoint() {
        assertEquals(
            "https://api.github.com/repos/kirktools/maidong-ktv/releases/latest",
            AppUpdateManager.LATEST_RELEASE_API,
        )
    }

    @Test fun parsesNewerReleaseAndMatchesBuildVariantApk() {
        val json = """
            {
              "tag_name": "v3.0.5",
              "name": "3.0.5 修复版",
              "body": "修复 403 并优化下载排队",
              "assets": [
                {"name": "maidong-ktv-3.0.5-debug.apk", "browser_download_url": "https://example.com/debug.apk"},
                {"name": "maidong-ktv-3.0.5-release.apk", "browser_download_url": "https://example.com/release.apk"}
              ]
            }
        """.trimIndent()

        val release = AppUpdateManager.parseRelease(json, "3.0.4", preferDebugApk = false)
        assertNotNull(release)
        assertEquals("3.0.5", release!!.version)
        assertEquals("https://example.com/release.apk", release.apkUrl)

        val debugRelease = AppUpdateManager.parseRelease(json, "3.0.4", preferDebugApk = true)
        assertNotNull(debugRelease)
        assertEquals("https://example.com/debug.apk", debugRelease!!.apkUrl)
    }

    @Test fun rejectsOppositeVariantAndSkipsChecksumSidecars() {
        val releaseOnlyJson = """
            {
              "tag_name": "v3.0.5",
              "name": null,
              "body": null,
              "assets": [
                {"name": "maidong-ktv-3.0.5.apk.sha256", "browser_download_url": "https://example.com/3.0.5.apk.sha256"},
                {"name": "maidong-ktv-3.0.5.apk", "browser_download_url": "https://example.com/3.0.5.apk"}
              ]
            }
        """.trimIndent()

        val release = AppUpdateManager.parseRelease(releaseOnlyJson, "3.0.4", preferDebugApk = false)
        assertNotNull(release)
        assertEquals("https://example.com/3.0.5.apk", release!!.apkUrl)
        assertEquals("麦动 KTV 3.0.5", release.title)
        assertEquals("", release.notes)

        assertNull(AppUpdateManager.parseRelease(releaseOnlyJson, "3.0.4", preferDebugApk = true))

        val devOnlyJson = """
            {
              "tag_name": "v3.0.5",
              "assets": [{"name": "maidong-ktv-3.0.5-dev.apk", "browser_download_url": "https://example.com/dev.apk"}]
            }
        """.trimIndent()
        assertNotNull(AppUpdateManager.parseRelease(devOnlyJson, "3.0.4", preferDebugApk = true))
        assertNull(AppUpdateManager.parseRelease(devOnlyJson, "3.0.4", preferDebugApk = false))
    }

    @Test fun ignoresSameOrOlderVersion() {
        val json = """
            {
              "tag_name": "3.0.4",
              "assets": [{"name": "maidong-ktv-3.0.4.apk", "browser_download_url": "https://example.com/3.0.4.apk"}]
            }
        """.trimIndent()
        assertNull(AppUpdateManager.parseRelease(json, "3.0.4"))
        assertNull(AppUpdateManager.parseRelease(json, "3.1.0"))
    }
}
