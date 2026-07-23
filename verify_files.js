import { readFile } from "node:fs/promises"
import { existsSync } from "node:fs"
import path from "node:path"
const __dirname = path.dirname(new URL(import.meta.url).pathname)
const files = [
    "manifest.json",
    "server.js",
    "index.html",
    "icon.svg",
    "package.json"
]
console.log("📋 文件验证报告")
console.log("=".repeat(50))
for (const file of files) {
    const filePath = path.join(__dirname, file)
    const exists = existsSync(filePath)
    if (exists) {
        const content = await readFile(filePath, "utf-8")
        console.log(`✅ ${file} (${content.length} 字符)`)
    } else {
        console.log(`❌ ${file} 不存在`)
    }
}
console.log("=".repeat(50))
console.log("📏 index.html 关键检查:")
const indexContent = await readFile(path.join(__dirname, "index.html"), "utf-8")
// 检查是否包含禁止内容
const forbidden = [
    "粘贴台词", "台词输入", "视频目录", "Pipeline", "FFmpeg", "FFprobe",
    "Whisper", "timeline.json", "subtitle_edits.json", "job/input"
]
for (const term of forbidden) {
    if (indexContent.includes(term)) {
        console.log(`❌ 包含禁止内容: "${term}"`)
    } else {
        console.log(`✅ 未包含: "${term}"`)
    }
}
// 检查必备功能
const required = [
    "upload-zone", "dragover", "accept=\".mp4\"", "multiple",
    "startSmartEdit", "saveSubtitleEdits", "exportVideo", "showHistory",
    "subtitle-overlay", "subtitle-list", "timeline-track",
    "正在导入视频", "正在识别人物说话", "正在删除重复片段",
    "正在生成字幕", "正在合成视频", "已完成，可精修字幕"
]
console.log("=".repeat(50))
console.log("🔍 必备功能检查:")
for (const term of required) {
    if (indexContent.includes(term)) {
        console.log(`✅ 包含: "${term}"`)
    } else {
        console.log(`❌ 缺少: "${term}"`)
    }
}
console.log("=".repeat(50))
console.log("✅ 验证完成")