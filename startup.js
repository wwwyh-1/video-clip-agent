#!/usr/bin/env node
/**
 * 视频剪辑智能体 - AiPy 启动入口
 * 
 * 功能：
 * 1. 先执行 bootstrap.ps1 检查并补全运行环境
 * 2. 设置环境变量（FFmpeg、FFprobe、ASR 等）
 * 3. 使用项目内置或系统 Node.js 启动原 server.js
 * 4. 将 server.js 的标准输入/输出/错误原样转发给 AiPy
 * 5. AiPy 退出时，子进程也正确退出
 * 
 * 注意：本文件由 AiPy 的 manifest.json 直接调用。
 * manifest.json 中的 command 可以是 "node" 或 "powershell.exe"。
 * 这里使用 node 启动本脚本，本脚本再通过 child_process 调用 bootstrap 和 server.js。
 */
import { spawn, execSync } from "node:child_process"
import { existsSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"
const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ProjectRoot = __dirname
// ========== 工具函数 ==========
function resolveNodePath() {
    /** 查找可用的 Node.js 路径 */
    // 1. 项目内置
    const builtin = path.join(ProjectRoot, "runtime", "node", "node.exe")
    if (existsSync(builtin)) return builtin
    // 2. 系统 PATH
    try {
        const which = execSync("where node", { encoding: "utf-8", shell: "cmd.exe" }).trim().split("\n")[0]
        if (which) return which.trim()
    } catch { }
    // 3. 常见安装路径
    const commonPaths = [
        path.join(process.env.LOCALAPPDATA || "", "Programs", "Node", "node.exe"),
        path.join(process.env.ProgramFiles || "C:\\Program Files", "nodejs", "node.exe"),
        path.join(process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)", "nodejs", "node.exe"),
    ]
    for (const p of commonPaths) {
        if (existsSync(p)) return p
    }
    return "node" // 最终回退
}
function resolvePythonPath() {
    /** 查找可用的 Python 路径 */
    const builtin = path.join(ProjectRoot, "runtime", "python", "python.exe")
    if (existsSync(builtin)) return builtin
    try {
        const which = execSync("where python", { encoding: "utf-8", shell: "cmd.exe" }).trim().split("\n")[0]
        if (which) return which.trim()
    } catch { }
    return "python"
}
function resolveFfmpegPath() {
    /** 查找可用的 FFmpeg 路径 */
    const builtin = path.join(ProjectRoot, "runtime", "ffmpeg", "bin", "ffmpeg.exe")
    if (existsSync(builtin)) return builtin
    try {
        const which = execSync("where ffmpeg", { encoding: "utf-8", shell: "cmd.exe" }).trim().split("\n")[0]
        if (which) return which.trim()
    } catch { }
    return null
}
function resolveFfprobePath() {
    /** 查找可用的 FFprobe 路径 */
    const builtin = path.join(ProjectRoot, "runtime", "ffmpeg", "bin", "ffprobe.exe")
    if (existsSync(builtin)) return builtin
    try {
        const which = execSync("where ffprobe", { encoding: "utf-8", shell: "cmd.exe" }).trim().split("\n")[0]
        if (which) return which.trim()
    } catch { }
    return null
}
function resolveModelDir() {
    /** 查找 Whisper 模型目录 */
    const modelDir = path.join(ProjectRoot, "models", "faster-whisper-base")
    if (existsSync(path.join(modelDir, "model.bin"))) return modelDir
    return null
}
// ========== 主流程 ==========
async function main() {
    // 阶段 1: 运行 bootstrap（如果存在且未完成）
    const bootstrapScript = path.join(ProjectRoot, "bootstrap", "bootstrap.ps1")
    const readyFlag = path.join(ProjectRoot, "bootstrap", ".bootstrap_ready")
    const logFile = path.join(ProjectRoot, "bootstrap", "bootstrap.log")
    let bootstrapNeeded = false
    if (existsSync(bootstrapScript)) {
        if (!existsSync(readyFlag)) {
            bootstrapNeeded = true
        } else {
            // 检查完成标志版本
            try {
                const fs = await import("node:fs/promises")
                const flagContent = (await fs.readFile(readyFlag, "utf-8")).trim()
                if (flagContent !== "1.0.0") {
                    bootstrapNeeded = true
                }
            } catch {
                bootstrapNeeded = true
            }
        }
    }
    if (bootstrapNeeded) {
        console.log(`[Bootstrap] 正在检查运行环境...`)
        console.log(`[Bootstrap] 日志文件: ${logFile}`)
        try {
            // 使用 PowerShell 执行 bootstrap 脚本
            const psArgs = [
                "-NoProfile",
                "-ExecutionPolicy", "Bypass",
                "-File", `"${bootstrapScript}"`
            ]
            const bootstrapResult = await new Promise((resolve, reject) => {
                const proc = spawn("powershell.exe", psArgs, {
                    cwd: ProjectRoot,
                    stdio: ["pipe", "pipe", "pipe"],
                    shell: true,
                    windowsHide: true,
                    env: { ...process.env }
                })
                let stdout = ""
                let stderr = ""
                proc.stdout.on("data", (data) => {
                    const text = data.toString()
                    stdout += text
                    // 只输出非标记行
                    const lines = text.split("\n").filter(l => !l.startsWith("BOOTSTRAP_") && !l.startsWith("PYTHON_PATH=") && !l.startsWith("NODE_PATH=") && !l.startsWith("FFMPEG_PATH=") && !l.startsWith("FFPROBE_PATH=") && !l.startsWith("MODEL_DIR=") && !l.startsWith("PROJECT_ROOT="))
                    for (const line of lines) {
                        if (line.trim()) process.stdout.write(line + "\n")
                    }
                })
                proc.stderr.on("data", (data) => {
                    stderr += data.toString()
                })
                proc.on("close", (code) => {
                    resolve({ code, stdout, stderr })
                })
                proc.on("error", reject)
            })
            if (bootstrapResult.code !== 0) {
                console.error(`[Bootstrap] 环境检查未完全通过（退出码: ${bootstrapResult.code}）`)
                console.error(`[Bootstrap] 请查看日志: ${logFile}`)
                // 不阻止启动，让 server.js 自行处理缺失依赖
            } else {
                console.log(`[Bootstrap] 环境检查完成`)
            }
        } catch (err) {
            console.error(`[Bootstrap] 执行失败: ${err.message}`)
            console.error(`[Bootstrap] 将尝试直接启动 server.js`)
        }
    } else {
        console.log(`[Bootstrap] 环境已就绪，跳过检查`)
    }
    // 阶段 2: 设置环境变量
    const ffmpegPath = resolveFfmpegPath()
    const ffprobePath = resolveFfprobePath()
    const modelDir = resolveModelDir()
    const pythonPath = resolvePythonPath()
    if (ffmpegPath) {
        process.env.FFMPEG_PATH = ffmpegPath
        console.log(`[ENV] FFMPEG_PATH=${ffmpegPath}`)
    }
    if (ffprobePath) {
        process.env.FFPROBE_PATH = ffprobePath
        console.log(`[ENV] FFPROBE_PATH=${ffprobePath}`)
    }
    if (modelDir) {
        process.env.ASR_MODEL_SIZE = modelDir
        console.log(`[ENV] ASR_MODEL_SIZE=${modelDir}`)
    }
    process.env.ASR_DEVICE = "cpu"
    process.env.ASR_COMPUTE_TYPE = "int8"
    process.env.PYTHONUTF8 = "1"
    process.env.PYTHONIOENCODING = "utf-8"
    process.env.HF_HUB_OFFLINE = "1"
    process.env.TRANSFORMERS_OFFLINE = "1"
    // 阶段 3: 启动原 server.js
    const serverScript = path.join(ProjectRoot, "server.js")
    if (!existsSync(serverScript)) {
        console.error(`[FATAL] server.js 不存在: ${serverScript}`)
        process.exit(1)
    }
    // 使用当前 Node.js 进程启动 server.js
    // 方式：直接 import server.js（作为子进程启动，保持独立进程空间）
    const nodePath = process.execPath // 使用当前 node
    console.log(`[Startup] 启动 server.js...`)
    console.log(`[Startup] Node: ${nodePath}`)
    console.log(`[Startup] Server: ${serverScript}`)
    const serverProcess = spawn(nodePath, [serverScript], {
        cwd: ProjectRoot,
        stdio: ["inherit", "inherit", "inherit"],
        shell: true,
        windowsHide: true,
        env: { ...process.env }
    })
    // 转发退出信号
    process.on("SIGINT", () => {
        serverProcess.kill("SIGINT")
    })
    process.on("SIGTERM", () => {
        serverProcess.kill("SIGTERM")
    })
    serverProcess.on("close", (code) => {
        process.exit(code || 0)
    })
    serverProcess.on("error", (err) => {
        console.error(`[FATAL] server.js 启动失败: ${err.message}`)
        process.exit(1)
    })
}
main().catch(err => {
    console.error(`[FATAL] 启动异常: ${err.message}`)
    process.exit(1)
})