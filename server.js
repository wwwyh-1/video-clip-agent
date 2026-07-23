#!/usr/bin/env node
/**
 * 视频剪辑智能体 - 服务端入口
 * 
 * 架构说明：
 * 1. 所有路径通过 config.json 中的 projectRoot 确定
 * 2. PathManager 统一管理所有路径
 * 3. 启动自检确保关键目录存在
 * 4. 友好错误处理，不返回 500
 */
import path from "node:path"
import { fileURLToPath } from "node:url"
import { createServer } from "node:http"
import { readFile, writeFile, mkdir, readdir, stat, copyFile, unlink } from "node:fs/promises"
import { existsSync } from "node:fs"
import { randomUUID } from "node:crypto"
import { spawn } from "node:child_process"
// ========== 路径管理 ==========
class PathManager {
    constructor(config) {
        this.projectRoot = path.resolve(__dirname, config.projectRoot)
        this.dataDir = path.join(this.projectRoot, "data")
        this.jobsDir = path.join(this.dataDir, "jobs")
        this.uploadsDir = path.join(this.dataDir, "uploads")
        this.appDir = path.join(this.projectRoot, "app")
        this.pipelineDir = path.join(this.appDir, "pipeline")
        this.pipelineScript = path.join(this.pipelineDir, "run_pipeline.py")
    }
    /** 获取 job 目录 */
    getJobDir(jobId) {
        return path.join(this.jobsDir, jobId)
    }
    /** 获取 job 的 input 目录 */
    getJobInputDir(jobId) {
        return path.join(this.jobsDir, jobId, "input")
    }
    /** 获取 job 的 output 目录 */
    getJobOutputDir(jobId) {
        return path.join(this.jobsDir, jobId, "output")
    }
    /** 获取 job 的 work 目录 */
    getJobWorkDir(jobId) {
        return path.join(this.jobsDir, jobId, "work")
    }
    /** 获取 job 的 subtitles 目录 */
    getJobSubtitlesDir(jobId) {
        return path.join(this.jobsDir, jobId, "work", "subtitles")
    }
    /** 获取 job 的 progress 文件 */
    getJobProgressPath(jobId) {
        return path.join(this.jobsDir, jobId, "progress.json")
    }
    /** 获取 job 的 job.json 文件 */
    getJobJsonPath(jobId) {
        return path.join(this.jobsDir, jobId, "job.json")
    }
    /** 获取上传文件路径 */
    getUploadPath(fileName) {
        return path.join(this.uploadsDir, fileName)
    }
}
// ========== 启动自检 ==========
async function startupCheck(configPath, paths) {
    const logs = []
    const timestamp = new Date().toISOString()
    logs.push(`[${timestamp}] ===== 启动自检开始 =====`)
    logs.push(`[${timestamp}] 配置文件: ${configPath}`)
    // 检查 config.json
    if (!existsSync(configPath)) {
        logs.push(`[${timestamp}] ❌ config.json 不存在: ${configPath}`)
        logs.push(`[${timestamp}] ===== 启动自检结束（失败） =====`)
        await writeFile(path.join(path.dirname(configPath), "startup.log"), logs.join("\n"), "utf-8")
        return { success: false, logs }
    }
    logs.push(`[${timestamp}] ✅ config.json 存在`)
    // 检查 projectRoot
    if (!existsSync(paths.projectRoot)) {
        logs.push(`[${timestamp}] ❌ projectRoot 不存在: ${paths.projectRoot}`)
        logs.push(`[${timestamp}] ===== 启动自检结束（失败） =====`)
        await writeFile(path.join(path.dirname(configPath), "startup.log"), logs.join("\n"), "utf-8")
        return { success: false, logs }
    }
    logs.push(`[${timestamp}] ✅ projectRoot: ${paths.projectRoot}`)
    // 检查 app 目录
    if (!existsSync(paths.appDir)) {
        logs.push(`[${timestamp}] ⚠️ app 目录不存在: ${paths.appDir}`)
    } else {
        logs.push(`[${timestamp}] ✅ app 目录存在`)
    }
    // 检查 pipeline 目录
    if (!existsSync(paths.pipelineDir)) {
        logs.push(`[${timestamp}] ⚠️ pipeline 目录不存在: ${paths.pipelineDir}`)
    } else {
        logs.push(`[${timestamp}] ✅ pipeline 目录存在`)
    }
    // 检查 data 目录
    if (!existsSync(paths.dataDir)) {
        logs.push(`[${timestamp}] ⚠️ data 目录不存在: ${paths.dataDir}`)
    } else {
        logs.push(`[${timestamp}] ✅ data 目录存在`)
    }
    logs.push(`[${timestamp}] ===== 启动自检结束（成功） =====`)
    await writeFile(path.join(path.dirname(configPath), "startup.log"), logs.join("\n"), "utf-8")
    return { success: true, logs }
}
// ========== 加载 .env 文件 ==========
const __dirname = path.dirname(fileURLToPath(import.meta.url))
const envPath = path.join(__dirname, ".env")
try {
    const envContent = await readFile(envPath, "utf-8")
    for (const line of envContent.split("\n")) {
        const trimmed = line.trim()
        if (!trimmed || trimmed.startsWith("#")) continue
        const eqIdx = trimmed.indexOf("=")
        if (eqIdx === -1) continue
        const key = trimmed.slice(0, eqIdx).trim()
        let value = trimmed.slice(eqIdx + 1).trim()
        // Remove surrounding quotes
        if ((value.startsWith('"') && value.endsWith('"')) ||
            (value.startsWith("'") && value.endsWith("'"))) {
            value = value.slice(1, -1)
        }
        // .env 文件中的值优先（覆盖系统环境变量中的同名变量）
        process.env[key] = value
    }
    console.log(`[ENV] 已加载 ${envPath}`)
} catch (error) {
    console.log(`[ENV] 未找到 .env 文件: ${envPath}`)
}
// ========== 配置加载 ==========
const configPath = path.join(__dirname, "config.json")
let config
try {
    const configContent = await readFile(configPath, "utf-8")
    config = JSON.parse(configContent)
} catch (error) {
    console.error("未找到项目配置，请检查 config.json")
    process.exit(1)
}
if (!config.projectRoot || !existsSync(config.projectRoot)) {
    console.error("项目目录不存在，请检查配置")
    process.exit(1)
}
const paths = new PathManager(config)
// 执行启动自检
const checkResult = await startupCheck(configPath, paths)
if (!checkResult.success) {
    console.error("启动自检失败，请查看 startup.log")
    // 仍然启动服务器，但记录错误
}
// ========== 工具函数 ==========
async function ensureDir(dir) {
    try { await mkdir(dir, { recursive: true }) } catch (e) { }
}
async function readBody(req) {
    const buffers = []
    for await (const chunk of req) {
        buffers.push(chunk)
    }
    return JSON.parse(Buffer.concat(buffers).toString())
}
/**
 * 统一解析可执行文件路径
 * 优先读取环境变量，再尝试项目内置路径，最后回退到系统 PATH
 */
function resolveExecutable(envName, fallbackNames = []) {
    // 1. 优先读取环境变量（.env 或系统环境变量）
    const envValue = process.env[envName]
    if (envValue && existsSync(envValue)) {
        return path.resolve(envValue)
    }
    // 2. 检查项目内置路径（根据 fallbackNames 中的文件名动态构建）
    const builtinDirs = [
        ["tools", "ffmpeg", "bin"],
        ["ffmpeg", "bin"],
    ]
    for (const name of fallbackNames) {
        for (const dirParts of builtinDirs) {
            const candidate = path.join(paths.projectRoot, ...dirParts, name)
            if (existsSync(candidate)) {
                return path.resolve(candidate)
            }
        }
    }
    // 3. 在系统 PATH 中查找
    for (const name of fallbackNames) {
        const pathDirs = (process.env.PATH || "").split(path.delimiter)
        for (const dir of pathDirs) {
            const candidate = path.join(dir, name)
            if (existsSync(candidate)) {
                return path.resolve(candidate)
            }
        }
    }
    // 4. 找不到返回 null，禁止回退到纯字符串
    return null
}
/**
 * 获取 FFmpeg 绝对路径
 * 优先读取 FFMPEG_PATH 环境变量，再检查项目内置路径，最后搜索系统 PATH
 * 找不到时返回 null（不再回退到字符串 "ffmpeg"）
 */
function getFfmpegPath() {
    return resolveExecutable("FFMPEG_PATH", ["ffmpeg.exe", "ffmpeg"])
}
/**
 * 获取 FFprobe 绝对路径
 * 优先读取 FFPROBE_PATH 环境变量，再检查项目内置路径，最后搜索系统 PATH
 * 找不到时返回 null（不再回退到字符串 "ffprobe"）
 */
function getFfprobePath() {
    return resolveExecutable("FFPROBE_PATH", ["ffprobe.exe", "ffprobe"])
}
/**
 * 转义字幕文件路径用于 FFmpeg subtitles 滤镜
 * Windows 路径需要：反斜杠→正斜杠，盘符冒号→\:
 */
function escapeSubtitlePathForFfmpeg(filePath) {
    return path.resolve(filePath)
        .replace(/\\/g, "/")
        .replace(/:/g, "\\:")
        .replace(/'/g, "\\'")
}
function ffmpegFilterPath(p) {
    // ffmpeg filter options treat \ and : as escape chars — must use / and escape :
    return p.replaceAll("\\", "/").replaceAll(":", "\\:")
}
function formatAssTime(seconds) {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor((seconds % 3600) / 60)
    const s = Math.floor(seconds % 60)
    const ms = Math.round((seconds - Math.floor(seconds)) * 100)
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}.${String(ms).padStart(2, "0")}`
}
function generateAss(subtitles, videoWidth = 1920, videoHeight = 1080) {
    const isPortrait = videoHeight > videoWidth
    const baseFontSize = isPortrait ? Math.round(videoWidth * 0.052) : Math.round(videoHeight * 0.052)
    const horizontalMargin = Math.round(videoWidth * 0.06)
    const verticalMargin = Math.round(videoHeight * 0.14)
    const usableWidth = videoWidth - horizontalMargin * 2
    const layoutText = (value) => {
        const text = String(value || "").replace(/\s+/g, " ").trim()
        if (!text) return { text: "", fontSize: baseFontSize }
        const preferredChars = isPortrait ? 16 : 26
        const splitAt = text.length > preferredChars ? Math.ceil(text.length / 2) : text.length
        const lines = splitAt < text.length ? [text.slice(0, splitAt), text.slice(splitAt)] : [text]
        const longestLine = Math.max(...lines.map(line => line.length), 1)
        const fittedFontSize = Math.floor(usableWidth / (longestLine * 1.05))
        return {
            text: lines.join("\\N"),
            fontSize: Math.max(12, Math.min(baseFontSize, fittedFontSize)),
        }
    }
    const header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        `PlayResX: ${videoWidth}`,
        `PlayResY: ${videoHeight}`,
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        `Style: Default,Microsoft YaHei,${baseFontSize},&H00FFFFFF,&H00111111,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,${horizontalMargin},${horizontalMargin},${verticalMargin},1`,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ].join("\n") + "\n"
    const events = subtitles.map((sub, i) => {
        const start = formatAssTime(sub.start || 0)
        const end = formatAssTime(sub.end || 0)
        const layout = layoutText(sub.text)
        return `Dialogue: 0,${start},${end},Default,,0,0,0,,{\\fs${layout.fontSize}}${layout.text}\n`
    }).join("")
    return header + events
}
function getVideoDimensions(videoPath) {
    const ffprobePath = getFfprobePath()
    if (!ffprobePath) return Promise.resolve({ width: 1920, height: 1080 })
    return new Promise((resolve) => {
        const args = ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", videoPath]
        const process = spawn(ffprobePath, args, { shell: false, windowsHide: true })
        let output = ""
        process.stdout.on("data", chunk => { output += chunk.toString() })
        process.on("error", () => resolve({ width: 1920, height: 1080 }))
        process.on("close", (code) => {
            try {
                const stream = code === 0 ? JSON.parse(output).streams?.[0] : null
                resolve(stream?.width && stream?.height ? { width: stream.width, height: stream.height } : { width: 1920, height: 1080 })
            } catch {
                resolve({ width: 1920, height: 1080 })
            }
        })
    })
}
function sendJSON(res, data, status = 200) {
    res.writeHead(status, { "Content-Type": "application/json" })
    res.end(JSON.stringify(data))
}
async function sendFile(res, filePath, contentType) {
    try {
        const content = await readFile(filePath)
        res.writeHead(200, { "Content-Type": contentType })
        res.end(content)
    } catch (error) {
        res.writeHead(404).end("Not Found")
    }
}
function parseMultipart(req) {
    return new Promise((resolve, reject) => {
        const contentType = req.headers["content-type"] || ""
        const boundaryMatch = contentType.match(/boundary=(?:"([^"]+)"|([^;]+))/)
        const boundary = boundaryMatch ? (boundaryMatch[1] || boundaryMatch[2]).trim() : ""
        if (!boundary) {
            reject(new Error("No boundary found"))
            return
        }
        const buffers = []
        req.on("data", chunk => buffers.push(chunk))
        req.on("end", () => {
            const raw = Buffer.concat(buffers)
            const parts = []
            const boundaryBuffer = Buffer.from(`--${boundary}`)
            const headerSeparator = Buffer.from("\r\n\r\n")
            const endBoundary = Buffer.from(`--${boundary}--`)
            let start = 0
            while (start < raw.length) {
                const boundaryStart = raw.indexOf(boundaryBuffer, start)
                if (boundaryStart === -1) break
                if (raw.subarray(boundaryStart, boundaryStart + endBoundary.length).equals(endBoundary)) break
                let headerStart = boundaryStart + boundaryBuffer.length
                if (raw[headerStart] === 13 && raw[headerStart + 1] === 10) {
                    headerStart += 2
                }
                const partStart = raw.indexOf(headerSeparator, headerStart)
                if (partStart === -1) break
                const headerStr = raw.subarray(headerStart, partStart).toString("utf-8")
                const nameMatch = headerStr.match(/name="([^"]+)"/)
                const filenameMatch = headerStr.match(/filename="([^"]+)"/)
                const contentStart = partStart + 4
                let contentEnd = raw.indexOf(Buffer.from(`\r\n--${boundary}`), contentStart)
                if (contentEnd === -1) contentEnd = raw.length
                const content = raw.subarray(contentStart, contentEnd)
                parts.push({
                    name: nameMatch ? nameMatch[1] : null,
                    filename: filenameMatch ? filenameMatch[1] : null,
                    data: content
                })
                start = contentEnd
            }
            resolve(parts)
        })
        req.on("error", reject)
    })
}
async function getJobsList() {
    const jobs = []
    try {
        const entries = await readdir(paths.jobsDir)
        for (const entry of entries) {
            const jobDir = paths.getJobDir(entry)
            const statResult = await stat(jobDir)
            if (statResult.isDirectory()) {
                const jobJsonPath = paths.getJobJsonPath(entry)
                let jobInfo = { id: entry, name: entry, status: "unknown" }
                if (existsSync(jobJsonPath)) {
                    try {
                        const content = await readFile(jobJsonPath, "utf-8")
                        jobInfo = { ...jobInfo, ...JSON.parse(content) }
                    } catch (e) { }
                }
                const outputDir = paths.getJobOutputDir(entry)
                let hasVideo = false
                if (existsSync(outputDir)) {
                    try {
                        const files = await readdir(outputDir)
                        hasVideo = files.some(f => f.endsWith(".mp4"))
                    } catch (e) { }
                }
                jobs.push({
                    id: entry,
                    name: jobInfo.name || entry,
                    status: jobInfo.status || (hasVideo ? "completed" : "unknown"),
                    hasVideo,
                    createdAt: statResult.birthtime || statResult.mtime
                })
            }
        }
    } catch (e) { }
    return jobs.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt))
}
// ========== HTTP 服务器 ==========
const server = createServer(async (req, res) => {
    const url = new URL(req.url, "http://localhost")
    try {
        // ========== 静态文件 ==========
        if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
            const filePath = path.join(__dirname, "index.html")
            try {
                let content = await readFile(filePath, "utf-8")
                res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" })
                res.end(content)
            } catch (error) {
                console.error("index.html 不存在:", filePath)
                res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" })
                res.end("页面文件未找到")
            }
            return
        }
        // ========== API 路由 ==========
        // 健康检查
        if (req.method === "GET" && url.pathname === "/api/health") {
            return sendJSON(res, { status: "ok", timestamp: new Date().toISOString() })
        }
        // 系统状态
        if (req.method === "GET" && url.pathname === "/api/system/status") {
            const pythonPath = process.platform === "win32" ? "python" : "python3"
            const ffmpegPath = getFfmpegPath()
            const ffprobePath = getFfprobePath()
            const checkCommand = (cmd) => {
                return new Promise((resolve) => {
                    // On Windows with Chinese paths, spawn with shell:true and quoted path
                    const useShell = process.platform === "win32" && (cmd.includes("\\") || cmd.includes(" "))
                    const proc = useShell
                        ? spawn(`"${cmd}"`, ["-version"], { stdio: "pipe", shell: true, windowsHide: true })
                        : spawn(cmd, ["-version"], { stdio: "pipe", windowsHide: true })
                    let output = ""
                    proc.stdout.on("data", (data) => { output += data.toString() })
                    proc.stderr.on("data", (data) => { output += data.toString() })
                    proc.on("close", (code) => {
                        resolve({ available: code === 0, version: output.trim().split("\n")[0] || "" })
                    })
                    proc.on("error", () => {
                        // Fallback: try with shell:true
                        if (!useShell) {
                            const fallback = spawn(`"${cmd}"`, ["-version"], { stdio: "pipe", shell: true, windowsHide: true })
                            let fbOutput = ""
                            fallback.stdout.on("data", (d) => { fbOutput += d.toString() })
                            fallback.stderr.on("data", (d) => { fbOutput += d.toString() })
                            fallback.on("close", (code) => {
                                resolve({ available: code === 0, version: fbOutput.trim().split("\n")[0] || "" })
                            })
                            fallback.on("error", () => resolve({ available: false, version: "" }))
                        } else {
                            resolve({ available: false, version: "" })
                        }
                    })
                    setTimeout(() => resolve({ available: false, version: "timeout" }), 10000)
                })
            }
            const [pythonCheck, ffmpegCheck, ffprobeCheck] = await Promise.all([
                checkCommand(pythonPath),
                ffmpegPath ? checkCommand(ffmpegPath) : Promise.resolve({ available: false, version: "未配置" }),
                ffprobePath ? checkCommand(ffprobePath) : Promise.resolve({ available: false, version: "未配置" })
            ])
            return sendJSON(res, {
                python: pythonCheck,
                ffmpeg: ffmpegCheck,
                ffprobe: ffprobeCheck,
                ffmpegPath,
                ffprobePath,
                jobsDir: paths.jobsDir,
                uploadsDir: paths.uploadsDir,
                projectRoot: paths.projectRoot
            })
        }
        // 上传文件
        if (req.method === "POST" && url.pathname === "/api/upload") {
            await ensureDir(paths.uploadsDir)
            const parts = await parseMultipart(req)
            const uploadedFiles = []
            for (const part of parts) {
                if (part.filename) {
                    const originalName = path.basename(part.filename)
                    const ext = path.extname(originalName).toLowerCase()
                    if (ext !== ".mp4") {
                        return sendJSON(res, { error: "当前仅支持 MP4 视频，请重新选择。" }, 400)
                    }
                    const uniqueName = `${Date.now()}_${originalName}`
                    const filePath = paths.getUploadPath(uniqueName)
                    await writeFile(filePath, part.data)
                    uploadedFiles.push({
                        originalName,
                        savedName: uniqueName,
                        path: filePath,
                        size: part.data.length
                    })
                }
            }
            if (uploadedFiles.length === 0) {
                return sendJSON(res, { error: "没有读取到上传的视频文件，请重新选择 MP4。" }, 400)
            }
            return sendJSON(res, { files: uploadedFiles })
        }
        // 获取上传文件列表
        if (req.method === "GET" && url.pathname === "/api/uploads") {
            await ensureDir(paths.uploadsDir)
            const files = await readdir(paths.uploadsDir)
            const fileInfos = []
            for (const file of files) {
                const filePath = paths.getUploadPath(file)
                const stats = await stat(filePath)
                fileInfos.push({
                    savedName: file,
                    size: stats.size,
                    createdAt: stats.birthtime || stats.mtime
                })
            }
            return sendJSON(res, { files: fileInfos.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt)) })
        }
        // 删除上传文件
        if (req.method === "POST" && url.pathname === "/api/upload/delete") {
            const body = await readBody(req)
            const filePath = paths.getUploadPath(body.fileName)
            try {
                await unlink(filePath)
                return sendJSON(res, { success: true })
            } catch (e) {
                return sendJSON(res, { error: "文件不存在" }, 404)
            }
        }
        // 开始智能剪辑
        if (req.method === "POST" && url.pathname === "/api/pipeline/start") {
            const body = await readBody(req)
            const { files } = body
            if (!files || files.length === 0) {
                return sendJSON(res, { error: "请先上传视频文件" }, 400)
            }
            const jobId = `job_${new Date().toISOString().replace(/[:.]/g, "").replace("T", "_").slice(0, 15)}_${randomUUID().slice(0, 6)}`
            const jobDir = paths.getJobDir(jobId)
            const inputDir = paths.getJobInputDir(jobId)
            await ensureDir(inputDir)
            await ensureDir(paths.getJobOutputDir(jobId))
            await ensureDir(paths.getJobWorkDir(jobId))
            const manifest = []
            for (let i = 0; i < files.length; i++) {
                const srcPath = paths.getUploadPath(files[i].savedName)
                const ext = path.extname(files[i].originalName || files[i].savedName)
                const destName = `video_${String(i + 1).padStart(2, "0")}${ext}`
                const destPath = path.join(inputDir, destName)
                await copyFile(srcPath, destPath)
                manifest.push({
                    index: i,
                    originalName: files[i].originalName || files[i].savedName,
                    fileName: destName,
                    filePath: destPath
                })
            }
            await writeFile(path.join(inputDir, "input_manifest.json"), JSON.stringify({ files: manifest }, null, 2))
            await writeFile(paths.getJobJsonPath(jobId), JSON.stringify({
                id: jobId,
                name: body.name || `剪辑任务 ${new Date().toLocaleString()}`,
                status: "running",
                createdAt: new Date().toISOString(),
                files: manifest
            }, null, 2))
            runPipeline(jobId, jobDir, inputDir).catch(err => {
                console.error(`Pipeline ${jobId} failed:`, err)
            })
            return sendJSON(res, { jobId, status: "started" })
        }
        // 获取 job 状态
        if (req.method === "GET" && url.pathname.startsWith("/api/job/")) {
            const jobId = url.pathname.replace("/api/job/", "")
            const jobDir = paths.getJobDir(jobId)
            if (!existsSync(jobDir)) {
                return sendJSON(res, { error: "任务不存在" }, 404)
            }
            const jobJsonPath = paths.getJobJsonPath(jobId)
            let jobInfo = { id: jobId, status: "unknown" }
            if (existsSync(jobJsonPath)) {
                try {
                    jobInfo = { ...jobInfo, ...JSON.parse(await readFile(jobJsonPath, "utf-8")) }
                } catch (e) { }
            }
            const outputDir = paths.getJobOutputDir(jobId)
            let outputFiles = []
            let hasFinalVideo = false
            let hasEditedVideo = false
            if (existsSync(outputDir)) {
                const files = await readdir(outputDir)
                outputFiles = files.filter(f => f.endsWith(".mp4"))
                hasFinalVideo = files.includes("final.mp4") || files.includes("final_with_subtitle.mp4")
                hasEditedVideo = files.includes("edited_final.mp4")
            }
            let subtitles = []
            const subtitleJsonPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitles.json")
            const subtitleDraftPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_draft.json")
            const subtitlePath = existsSync(subtitleJsonPath) ? subtitleJsonPath :
                existsSync(subtitleDraftPath) ? subtitleDraftPath : null
            if (subtitlePath) {
                try {
                    const subContent = await readFile(subtitlePath, "utf-8")
                    const parsed = JSON.parse(subContent)
                    // subtitles.json is {schema_version, job_id, subtitles: [...]}
                    // subtitle_draft.json is a flat array [...]
                    subtitles = Array.isArray(parsed) ? parsed : (parsed.subtitles || [])
                } catch (e) { }
            }
            const progressPath = paths.getJobProgressPath(jobId)
            let progress = {}
            if (existsSync(progressPath)) {
                try {
                    progress = JSON.parse(await readFile(progressPath, "utf-8"))
                } catch (e) { }
            }
            return sendJSON(res, {
                ...jobInfo,
                outputFiles,
                hasFinalVideo,
                hasEditedVideo,
                subtitles,
                progress
            })
        }
        // 获取 jobs 列表
        if (req.method === "GET" && url.pathname === "/api/jobs") {
            const jobs = await getJobsList()
            return sendJSON(res, { jobs })
        }
        // 保存字幕修改
        if (req.method === "POST" && url.pathname === "/api/subtitle/save") {
            const body = await readBody(req)
            const { jobId, subtitles } = body
            if (!jobId || !subtitles) {
                return sendJSON(res, { error: "缺少必要参数" }, 400)
            }
            const subtitleEditPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edits.json")
            await ensureDir(paths.getJobSubtitlesDir(jobId))
            await writeFile(subtitleEditPath, JSON.stringify(subtitles, null, 2))
            const editedSrtPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edited.srt")
            let srtContent = ""
            subtitles.forEach((sub, i) => {
                const start = formatTime(sub.start || 0)
                const end = formatTime(sub.end || 0)
                srtContent += `${i + 1}\n${start} --> ${end}\n${sub.text || ""}\n\n`
            })
            await writeFile(editedSrtPath, srtContent)
            // Also generate ASS file with controlled styles
            const editedAssPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edited.ass")
            await writeFile(editedAssPath, generateAss(subtitles))
            return sendJSON(res, { success: true, message: "字幕已保存" })
        }
        // 导出新版视频
        if (req.method === "POST" && url.pathname === "/api/video/export") {
            const body = await readBody(req)
            const { jobId } = body
            if (!jobId) {
                return sendJSON(res, { error: "缺少任务ID" }, 400)
            }
            const outputDir = paths.getJobOutputDir(jobId)
            const editedAssPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edited.ass")
            const editedSrtPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edited.srt")
            const finalNoSubPath = path.join(outputDir, "final_no_subtitle.mp4")
            const finalVideoPath = path.join(outputDir, "final.mp4")
            const finalWithSubPath = path.join(outputDir, "final_with_subtitle.mp4")
            const editedFinalPath = path.join(outputDir, "edited_final.mp4")
            // === 导出前自检 ===
            const ffmpegPath = getFfmpegPath()
            if (!ffmpegPath) {
                console.error(`[导出失败] ffmpeg 未找到，请设置 FFMPEG_PATH 环境变量或安装 FFmpeg`)
                return sendJSON(res, {
                    error: "视频导出失败，请检查视频处理组件配置。"
                }, 503)
            }
            // Use no-subtitle version as source to avoid double burn
            let sourceVideo = finalNoSubPath
            if (!existsSync(sourceVideo)) {
                sourceVideo = finalWithSubPath
            }
            if (!existsSync(sourceVideo)) {
                sourceVideo = finalVideoPath
            }
            if (!existsSync(sourceVideo)) {
                return sendJSON(res, { error: "未找到原始视频" }, 404)
            }
            // 检查源视频文件大小
            // 导出前按源视频的横竖尺寸重新生成 ASS，确保字幕位置和字号自适应。
            const subtitleEditPath = path.join(paths.getJobSubtitlesDir(jobId), "subtitle_edits.json")
            if (existsSync(subtitleEditPath)) {
                const subtitles = JSON.parse(await readFile(subtitleEditPath, "utf-8"))
                const { width, height } = await getVideoDimensions(sourceVideo)
                await writeFile(editedAssPath, generateAss(subtitles, width, height))
            }
            const sourceStat = await stat(sourceVideo)
            if (sourceStat.size === 0) {
                return sendJSON(res, { error: "原始视频文件为空，无法导出" }, 400)
            }
            // 检查字幕文件
            const subtitleFile = existsSync(editedAssPath) ? editedAssPath : editedSrtPath
            if (!existsSync(subtitleFile)) {
                return sendJSON(res, { error: "未找到编辑后的字幕文件" }, 404)
            }
            // 检查字幕文件大小
            const subStat = await stat(subtitleFile)
            if (subStat.size === 0) {
                return sendJSON(res, { error: "字幕文件为空" }, 400)
            }
            // 检查输出目录
            await ensureDir(outputDir)
            // 确保不覆盖原始视频
            if (editedFinalPath === sourceVideo) {
                return sendJSON(res, { error: "输出路径与源视频相同，导出中止" }, 400)
            }
            try {
                // 使用转义后的字幕路径
                const subtitleFilterPath = escapeSubtitlePathForFfmpeg(subtitleFile)
                console.log(`[导出] ffmpegPath: ${ffmpegPath}`)
                console.log(`[导出] sourceVideo: ${sourceVideo}`)
                console.log(`[导出] subtitleFile: ${subtitleFile}`)
                console.log(`[导出] subtitleFilterPath: ${subtitleFilterPath}`)
                console.log(`[导出] editedFinalPath: ${editedFinalPath}`)
                const args = [
                    "-i", sourceVideo,
                    "-vf", `subtitles='${subtitleFilterPath}'`,
                    "-c:a", "copy",
                    "-y", editedFinalPath
                ]
                console.log(`[导出] args: ${JSON.stringify(args)}`)
                await new Promise((resolve, reject) => {
                    // 使用参数数组 + shell:false，避免命令字符串拼接问题
                    // Windows 中文路径通过 spawn 的参数数组直接传递，无需 shell 转义
                    const ffmpeg = spawn(ffmpegPath, args, {
                        shell: false,
                        windowsHide: true,
                        stdio: "pipe"
                    })
                    let stderr = ""
                    let stdout = ""
                    ffmpeg.stdout.on("data", (data) => { stdout += data.toString() })
                    ffmpeg.stderr.on("data", (data) => { stderr += data.toString() })
                    ffmpeg.on("close", (code) => {
                        if (code === 0) {
                            resolve()
                        } else {
                            const errorDetail = {
                                ffmpegPath,
                                args,
                                exitCode: code,
                                stderr: stderr.slice(-500),
                                sourceVideo,
                                editedSrtPath,
                                editedFinalPath
                            }
                            console.error(`[导出失败] 详情:`, JSON.stringify(errorDetail, null, 2))
                            reject(new Error(`ffmpeg exit code ${code}`))
                        }
                    })
                    ffmpeg.on("error", (err) => {
                        const errorDetail = {
                            ffmpegPath,
                            args,
                            error: err.message,
                            sourceVideo,
                            editedSrtPath,
                            editedFinalPath
                        }
                        console.error(`[导出失败] spawn错误:`, JSON.stringify(errorDetail, null, 2))
                        reject(err)
                    })
                    setTimeout(() => reject(new Error("ffmpeg timeout after 5 minutes")), 300000)
                })
                // === 导出后真实验证 ===
                if (!existsSync(editedFinalPath)) {
                    return sendJSON(res, { error: "视频导出失败，输出文件未生成" }, 500)
                }
                const finalStat = await stat(editedFinalPath)
                if (finalStat.size === 0) {
                    return sendJSON(res, { error: "视频导出失败，输出文件为空" }, 500)
                }
                console.log(`[导出成功] edited_final.mp4 大小: ${finalStat.size} 字节`)
                return sendJSON(res, { success: true, videoPath: editedFinalPath, message: "新版视频已生成" })
            } catch (e) {
                console.error(`[导出失败] 异常:`, e.message)
                // 不把 ENOENT 或完整堆栈弹给普通用户
                if (e.message && e.message.includes("ENOENT")) {
                    return sendJSON(res, {
                        error: "视频导出失败，请检查视频处理组件配置。"
                    }, 503)
                }
                return sendJSON(res, {
                    error: "视频导出失败，请检查视频处理组件配置。"
                }, 500)
            }
        }
        // 获取视频文件
        if (req.method === "GET" && url.pathname.startsWith("/api/video/")) {
            const videoRelPath = url.pathname.replace("/api/video/", "")
            let fullPath
            if (videoRelPath.includes("/") || videoRelPath.includes("\\")) {
                fullPath = path.join(paths.jobsDir, videoRelPath)
            } else {
                fullPath = path.join(paths.jobsDir, videoRelPath)
            }
            if (!existsSync(fullPath)) {
                return sendJSON(res, { error: "视频不存在" }, 404)
            }
            const stats = await stat(fullPath)
            const fileSize = stats.size
            const range = req.headers.range
            if (range) {
                const parts = range.replace(/bytes=/, "").split("-")
                const start = parseInt(parts[0], 10)
                const end = parts[1] ? parseInt(parts[1], 10) : fileSize - 1
                const chunksize = (end - start) + 1
                const file = await readFile(fullPath)
                res.writeHead(206, {
                    "Content-Range": `bytes ${start}-${end}/${fileSize}`,
                    "Accept-Ranges": "bytes",
                    "Content-Length": chunksize,
                    "Content-Type": "video/mp4"
                })
                res.end(file.subarray(start, end + 1))
            } else {
                const file = await readFile(fullPath)
                res.writeHead(200, {
                    "Content-Length": fileSize,
                    "Content-Type": "video/mp4"
                })
                res.end(file)
            }
            return
        }
        res.writeHead(404).end("Not Found")
    } catch (error) {
        console.error("Request error:", error)
        sendJSON(res, { error: error.message }, 500)
    }
})
// ========== Pipeline 运行函数 ==========
async function runPipeline(jobId, jobDir, inputDir) {
    const progressPath = paths.getJobProgressPath(jobId)
    const updateProgress = async (step, message, percent) => {
        try {
            await writeFile(progressPath, JSON.stringify({ step, message, percent, updatedAt: new Date().toISOString() }, null, 2))
        } catch (e) { }
    }
    try {
        await updateProgress("import", "正在导入视频", 5)
        const inputManifestPath = path.join(inputDir, "input_manifest.json")
        const manifest = JSON.parse(await readFile(inputManifestPath, "utf-8"))
        await updateProgress("analyze", "正在分析视频内容", 15)
        // ====== [便携部署] Python 路径解析 - 这是唯一修改 ======
        // 查找顺序：.venv → runtime/python → 系统 PATH
        const venvPython = process.platform === "win32"
            ? path.join(paths.projectRoot, ".venv", "Scripts", "python.exe")
            : path.join(paths.projectRoot, ".venv", "bin", "python")
        const runtimePython = path.join(paths.projectRoot, "runtime", "python", "python.exe")
        let pythonPath
        if (existsSync(venvPython)) {
            pythonPath = venvPython
        } else if (existsSync(runtimePython)) {
            pythonPath = runtimePython
        } else {
            pythonPath = process.platform === "win32" ? "python" : "python3"
        }
        // ====== 修改结束 ======
        const pipelineScript = paths.pipelineScript
        await updateProgress("asr", "正在识别人物说话", 30)
        await updateProgress("dedupe", "正在删除重复片段", 50)
        await updateProgress("subtitle", "正在生成字幕", 70)
        await updateProgress("render", "正在合成视频", 85)
        await new Promise((resolve, reject) => {
            const ffmpegPath = getFfmpegPath()
            const ffprobePath = getFfprobePath()
            const pipelineArgs = [pipelineScript, "--input_dir", inputDir, "--job_id", jobId]
            // 通过环境变量传递 ffmpeg/ffprobe 路径（Python 端 ffmpeg()/ffprobe() 优先读环境变量）
            const pipelineEnv = { ...process.env, PYTHONUNBUFFERED: "1" }
            if (ffmpegPath) {
                pipelineEnv.FFMPEG_PATH = ffmpegPath
            }
            if (ffprobePath) {
                pipelineEnv.FFPROBE_PATH = ffprobePath
            }
            console.log(`[Pipeline] FFMPEG_PATH=${pipelineEnv.FFMPEG_PATH || '(未设置)'}`)
            console.log(`[Pipeline] FFPROBE_PATH=${pipelineEnv.FFPROBE_PATH || '(未设置)'}`)
            const proc = spawn(pythonPath, pipelineArgs, {
                stdio: "pipe",
                env: pipelineEnv
            })
            let output = ""
            proc.stdout.on("data", (data) => {
                const msg = data.toString()
                output += msg
                if (msg.includes("PROGRESS:")) {
                    const match = msg.match(/PROGRESS:\s*(\d+)\s*(.*)/)
                    if (match) {
                        updateProgress("running", match[2].trim(), parseInt(match[1]))
                    }
                }
            })
            proc.stderr.on("data", (data) => {
                output += data.toString()
            })
            proc.on("close", (code) => {
                if (code === 0) resolve()
                else reject(new Error(`Pipeline exit code ${code}\n${output.slice(-500)}`))
            })
            proc.on("error", reject)
            setTimeout(() => reject(new Error("Pipeline timeout after 30 minutes")), 1800000)
        })
        await updateProgress("complete", "已完成，可精修字幕", 100)
        const jobJsonPath = paths.getJobJsonPath(jobId)
        const jobInfo = JSON.parse(await readFile(jobJsonPath, "utf-8"))
        jobInfo.status = "completed"
        jobInfo.completedAt = new Date().toISOString()
        await writeFile(jobJsonPath, JSON.stringify(jobInfo, null, 2))
    } catch (error) {
        console.error(`Pipeline ${jobId} error:`, error)
        await updateProgress("error", `处理失败: ${error.message}`, 0)
        try {
            const jobJsonPath = paths.getJobJsonPath(jobId)
            const jobInfo = JSON.parse(await readFile(jobJsonPath, "utf-8"))
            jobInfo.status = "failed"
            jobInfo.error = error.message
            await writeFile(jobJsonPath, JSON.stringify(jobInfo, null, 2))
        } catch (e) { }
    }
}
function formatTime(seconds) {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor((seconds % 3600) / 60)
    const s = seconds % 60
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},000`
}
// ========== 启动时打印路径信息 ==========
console.log(`[PATH] PROJECT_ROOT=${paths.projectRoot}`)
console.log(`[PATH] FFMPEG_PATH=${getFfmpegPath() || "❌ 未找到"}`)
console.log(`[PATH] FFPROBE_PATH=${getFfprobePath() || "❌ 未找到"}`)
console.log(`[PATH] PYTHON_PATH=${process.platform === "win32" ? "python" : "python3"}`)
// ========== 启动服务器 ==========
server.listen(0, () => {
    console.log(JSON.stringify({
        "type": "http_start",
        "port": server.address().port
    }))
})
process.on("SIGINT", () => {
    console.log("Server shutdown complete")
    process.exit(0)
})