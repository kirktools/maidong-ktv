const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);
const uiState = {
  page: 1, query: "", searchMode: "song", busy: false,
  hotPage: 1, hotPageSize: 10, hotBusy: false,
  visible: true, connected: false, heartbeatFailures: 0,
  lastQueueSig: "", lastCurrentId: "",
  refreshEpoch: 0, pendingRefresh: false
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;"
  }[char]));
}

function setConnected(connected) {
  uiState.connected = connected;
  $("#offline").classList.toggle("hidden", connected);
  $("#connection").innerHTML = connected
    ? "<span></span>已连接麦动 KTV"
    : "<span></span>正在连接麦动 KTV…";
}

async function api(path, options = {}, timeoutMs = 8000) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    let response;
    try {
      response = await fetch(path, {
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        ...options,
        signal: controller.signal
      });
    } catch (error) { throw error; }
    // A server response proves connectivity even when an operation is rejected.
    setConnected(true);
    uiState.heartbeatFailures = 0;
    const data = await response.json();
    if (!response.ok || data.ok === false) throw new Error(data.error || "操作失败");
    return data;
  } finally { window.clearTimeout(timeout); }
}

function toast(text) {
  const element = $("#toast");
  element.textContent = text;
  element.classList.add("show");
  window.setTimeout(() => element.classList.remove("show"), 1600);
}

function formatSpeed(bytesPerSec) {
  if (!bytesPerSec || bytesPerSec < 1024) return "";
  if (bytesPerSec >= 1048576) return ` · ${(bytesPerSec / 1048576).toFixed(1)} MB/s`;
  return ` · ${Math.round(bytesPerSec / 1024)} KB/s`;
}

/* Display-only source label. Falls back to the stock binary payload when the
   server does not provide `source` (e.g. an older TV build). */
function sourceLabel(song) {
  if (song.source === "local" || song.local === true) return ["本地", "ok"];
  if (song.source === "nas") return ["NAS 直读", "ok"];
  if (song.source === "yc") return ["在线播放", "ok"];
  const progress = Math.max(0, Math.min(100, Number(song.downloadProgress) || 0));
  if (song.downloadState === "downloading") {
    return [`下载中 ${progress}%${formatSpeed(song.downloadSpeed)}`, "downloading"];
  }
  if (song.downloadState === "queued") {
    const pos = Number(song.queuePosition);
    return [pos > 0 ? `排队中 #${pos}` : "排队中", "queued"];
  }
  if (song.downloadState === "paused") return [`已暂停 ${progress}%`, "muted"];
  if (song.downloadState === "failed") return ["下载失败", "warn"];
  if (song.source === "online") return ["需下载", "warn"];
  return ["在线", "warn"];
}

function songRow(song, queue = false, current = false, index = 0, ranking = false) {
  const number = current ? "♪" : String(index + 1).padStart(2, "0");
  const [label, tone] = sourceLabel(song);
  const actions = queue && !current
    ? '<button class="top">置顶</button><button class="delete" aria-label="删除">×</button>'
    : !queue ? `<button class="order"${song.queued ? " disabled" : ""}>${song.queued ? "已点" : "点歌"}</button>` : "";
  const baseSource = song.source || (song.local === true ? "local" : "online");
  const dlState = song.downloadState || "none";
  return `<div class="song${ranking && index < 3 ? " podium" : ""}" data-id="${escapeHtml(song.id)}" data-source="${escapeHtml(baseSource)}">
    <div class="song-index">${number}</div>
    <div class="info">${current ? '<span class="playing">正在播放</span>' : ""}<b>${escapeHtml(song.title)}</b><p><span class="source-badge ${tone}" data-dl-state="${escapeHtml(dlState)}">${escapeHtml(label)}</span>${escapeHtml(song.singer)}${song.language ? " · " + escapeHtml(song.language) : ""}</p></div>
    ${actions}
  </div>`;
}

function syncSongRowsFromState(data) {
  const dlMap = new Map((data.downloads || []).map((item) => [item.id, item]));
  const queuedSet = new Set(data.queuedIds || []);
  const completedSet = new Set(data.completedIds || []);
  $$(".song[data-id]").forEach((row) => {
    const id = row.dataset.id;
    const badge = row.querySelector(".source-badge");
    const dl = dlMap.get(id);
    if (badge) {
      if (completedSet.has(id)) {
        row.dataset.source = "local";
        badge.textContent = "本地";
        badge.className = "source-badge ok";
        badge.dataset.dlState = "none";
      } else if (dl) {
        const [label, tone] = sourceLabel({
          source: "online",
          downloadState: dl.state,
          downloadProgress: dl.progress,
          downloadSpeed: dl.speed,
          queuePosition: dl.queuePosition
        });
        badge.textContent = label;
        badge.className = `source-badge ${tone}`;
        badge.dataset.dlState = dl.state || "none";
      } else if (badge.dataset.dlState && badge.dataset.dlState !== "none") {
        const [label, tone] = sourceLabel({ source: row.dataset.source || "online" });
        badge.textContent = label;
        badge.className = `source-badge ${tone}`;
        badge.dataset.dlState = "none";
      }
    }
    const orderBtn = row.querySelector("button.order");
    if (orderBtn && Array.isArray(data.queuedIds)) {
      const isQueued = queuedSet.has(id);
      orderBtn.disabled = isQueued;
      orderBtn.textContent = isQueued ? "已点" : "点歌";
    }
  });
}

function openPage(name) {
  $$("nav button,.page").forEach((element) => element.classList.remove("active"));
  $(`nav button[data-page="${name}"]`)?.classList.add("active");
  $("#" + name)?.classList.add("active");
  if (name === "queue") loadQueue();
  if (name === "search" && !$("#hotList").children.length) loadHot(1);
}

let refreshing = false;
async function refresh(force = false) {
  if (refreshing) {
    if (force) uiState.pendingRefresh = true;
    return;
  }
  refreshing = true;
  const epoch = uiState.refreshEpoch;
  try {
    const data = await api("/api/v1/state");
    if (epoch !== uiState.refreshEpoch) return;
    const current = data.current || {};
    const count = data.queueSize || 0;
    $("#nowTitle").textContent = current.title || "暂无歌曲";
    $("#nowSinger").textContent = current.singer || "请先点一首喜欢的歌";
    $("#queueBadge b").textContent = count;
    $("#navCount").textContent = count;
    $("#navCount").classList.toggle("hidden", count === 0);
    $("#playButton span:last-child").textContent = data.playing ? "暂停" : "继续";
    $("#playButton").dataset.action = data.playing ? "pause" : "resume";
    $("#playButton .control-icon").textContent = data.playing ? "Ⅱ" : "▶";
    $("#musicVolume").value = data.musicVolume ?? 70;
    $("#micVolume").value = data.micVolume ?? 70;
    $("#musicValue").textContent = data.musicVolume ?? 70;
    $("#micValue").textContent = data.micVolume ?? 70;
    $("#original").classList.toggle("active", data.vocalMode === "original");
    $("#accompany").classList.toggle("active", data.vocalMode !== "original");
    $("#nextSong").textContent = data.next?.title || "队列为空";
    syncSongRowsFromState(data);
    const currentId = current.id || "";
    const queueSig = Array.isArray(data.queuedIds) ? data.queuedIds.join(",") : String(count);
    const queueChanged = uiState.lastQueueSig !== queueSig || uiState.lastCurrentId !== currentId;
    uiState.lastQueueSig = queueSig;
    uiState.lastCurrentId = currentId;
    if (queueChanged && $("#queue")?.classList.contains("active")) loadQueue();
  } catch (error) {
    // A slow search or suspended mobile tab is not proof of a lost LAN connection.
    // Only consecutive heartbeat failures change the connectivity indicator.
    uiState.heartbeatFailures += 1;
    if (uiState.heartbeatFailures >= 3) setConnected(false);
    console.warn('状态更新失败', error.message);
  } finally {
    refreshing = false;
    if (uiState.pendingRefresh) {
      uiState.pendingRefresh = false;
      refresh(false);
    }
  }
}

async function playerAction(action) {
  try {
    await api("/api/v1/player/actions", { method: "POST", body: JSON.stringify({ action }) });
    await refresh();
  } catch (error) { toast(error.message); }
}

async function updateAudio(values) {
  try {
    await api("/api/v1/player/audio", { method: "PATCH", body: JSON.stringify(values) });
    await refresh();
  } catch (error) { toast(error.message); }
}

async function search(reset = true) {
  if (uiState.busy) return;
  if (reset) {
    uiState.page = 1;
    uiState.query = $("#query").value.trim();
    if (!uiState.query) {
      toast(`请输入${uiState.searchMode === "singer" ? "歌手" : "歌曲"}名称`);
      $("#query").focus();
      return;
    }
    $("#results").innerHTML = "";
    $("#searchResultBlock").classList.remove("hidden");
    $("#resultTitle").textContent = uiState.searchMode === "singer" ? "歌手搜索结果" : "歌曲搜索结果";
    $("#resultSummary").textContent = `正在搜索“${uiState.query}”`;
  }
  uiState.busy = true;
  try {
    // 老电视上曲库搜索较慢，单独放宽搜索请求的超时。
    const data = await api(`/api/v1/songs?q=${encodeURIComponent(uiState.query)}&type=${uiState.searchMode}&page=${uiState.page}&pageSize=20`, {}, 30000);
    const rows = (data.songs || []).map((song, index) => songRow(song, false, false, (uiState.page - 1) * 20 + index)).join("");
    if (rows) $("#results").insertAdjacentHTML("beforeend", rows);
    else if (reset) $("#results").innerHTML = '<div class="empty">没有找到相关歌曲<br><small>请更换关键词后重试</small></div>';
    $("#resultSummary").textContent = `“${uiState.query}” · 本地优先${data.hasMore ? "，还有更多" : ""}`;
    $("#more").classList.toggle("hidden", !data.hasMore);
    uiState.page += 1;
  } catch (error) { toast(error.message); }
  finally { uiState.busy = false; }
}

async function loadHot(page) {
  if (uiState.hotBusy || page < 1) return;
  uiState.hotBusy = true;
  $("#hotPrev").disabled = true;
  $("#hotNext").disabled = true;
  $("#hotSummary").textContent = "正在加载…";
  try {
    const data = await api(`/api/v1/hot?page=${page}&pageSize=${uiState.hotPageSize}`);
    uiState.hotPage = data.page || page;
    const songs = data.songs || [];
    $("#hotList").innerHTML = songs.map((song, index) =>
      songRow(song, false, false, (uiState.hotPage - 1) * uiState.hotPageSize + index, true)
    ).join("") || '<div class="empty compact">暂无热歌排行</div>';
    $("#hotPage").textContent = `第 ${uiState.hotPage} 页`;
    $("#hotSummary").textContent = songs.length ? `第 ${(uiState.hotPage - 1) * uiState.hotPageSize + 1}-${(uiState.hotPage - 1) * uiState.hotPageSize + songs.length} 首 · 本地优先` : "暂无数据";
    $("#hotPrev").disabled = !data.hasPrevious;
    $("#hotNext").disabled = !data.hasMore;
    if (page > 1) $("#hot").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    $("#hotList").innerHTML = '<div class="empty compact">热歌排行加载失败</div>';
    $("#hotSummary").textContent = "请点击翻页重试";
    $("#hotPrev").disabled = uiState.hotPage <= 1;
    $("#hotNext").disabled = false;
    toast(error.message);
  } finally { uiState.hotBusy = false; }
}

async function loadQueue() {
  try {
    const data = await api("/api/v1/queue");
    const queue = data.queue || [];
    const hasCurrentId = Object.prototype.hasOwnProperty.call(data, "currentId");
    const currentId = data.currentId || "";
    $("#queueCount").textContent = `${queue.length} 首`;
    $("#queueList").innerHTML = queue.map((song, index) => {
      const isCurrent = hasCurrentId ? (currentId !== "" && song.id === currentId) : index === 0;
      return songRow(song, true, isCurrent, index);
    }).join("") || '<div class="empty">还没有点歌<br><small>去曲库选一首喜欢的歌吧</small></div>';
  } catch (error) { toast(error.message); }
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.dataset.page) openPage(button.dataset.page);
  if (button.dataset.action) playerAction(button.dataset.action);
  if (button.dataset.vocal) updateAudio({ vocalMode: button.dataset.vocal });
  if (button.dataset.searchMode) {
    uiState.searchMode = button.dataset.searchMode;
    $$('[data-search-mode]').forEach((item) => item.classList.toggle("active", item === button));
    $("#query").placeholder = uiState.searchMode === "singer" ? "输入歌手名或拼音" : "输入歌名、歌手或拼音";
    $("#query").value = "";
    $("#results").innerHTML = "";
    $("#searchResultBlock").classList.add("hidden");
    $("#more").classList.add("hidden");
    $("#query").focus();
  }
  const row = button.closest(".song");
  if (row && button.classList.contains("order")) {
    try {
      uiState.refreshEpoch += 1;
      const res = await api("/api/v1/queue", { method: "POST", body: JSON.stringify({ songId: row.dataset.id }) });
      button.textContent = "已点"; button.disabled = true; toast(res.message || "已加入歌单"); refresh(true);
    } catch (error) { toast(error.message); }
  }
  if (row && button.classList.contains("top")) {
    try {
      await api("/api/v1/queue/" + encodeURIComponent(row.dataset.id), { method: "PATCH", body: "{}" });
      toast("已置顶为下一首"); loadQueue();
    } catch (error) { toast(error.message); }
  }
  if (row && button.classList.contains("delete")) {
    try {
      await api("/api/v1/queue/" + encodeURIComponent(row.dataset.id), { method: "DELETE" });
      toast("已从歌单移除"); loadQueue(); refresh();
    } catch (error) { toast(error.message); }
  }
});

$("#searchForm").addEventListener("submit", (event) => { event.preventDefault(); search(); });
$("#more").addEventListener("click", () => search(false));
$("#hotPrev").addEventListener("click", () => loadHot(uiState.hotPage - 1));
$("#hotNext").addEventListener("click", () => loadHot(uiState.hotPage + 1));
["music", "mic"].forEach((kind) => {
  $("#" + kind + "Volume").addEventListener("input", (event) => { $("#" + kind + "Value").textContent = event.target.value; });
  $("#" + kind + "Volume").addEventListener("change", (event) => updateAudio({ [kind + "Volume"]: Number(event.target.value) }));
});
let heartbeatTimer;
let heartbeatRunning = false;
async function heartbeat() {
  if (heartbeatRunning) return;
  heartbeatRunning = true;
  window.clearTimeout(heartbeatTimer);
  try {
    if (uiState.visible) await refresh();
  } finally {
    heartbeatRunning = false;
    heartbeatTimer = window.setTimeout(heartbeat,
      uiState.connected ? 1500 : Math.min(8000, 1500 * (uiState.heartbeatFailures + 1)));
  }
}
function resumeConnection() {
  uiState.visible = !document.hidden;
  if (uiState.visible) heartbeat();
}
document.addEventListener("visibilitychange", resumeConnection);
window.addEventListener("pageshow", resumeConnection);
window.addEventListener("online", resumeConnection);
heartbeat();
loadHot(1);
