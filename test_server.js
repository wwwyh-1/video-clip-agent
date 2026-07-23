#!/usr/bin/env node
import path from "node:path";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { existsSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, "..");
async function readBody(req) {
  const buffers = [];
  for await (const chunk of req) buffers.push(chunk);
  return JSON.parse(Buffer.concat(buffers).toString());
}
function sendJSON(res, data, status = 200) {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(data));
}
async function sendFile(res, filePath, contentType) {
  try {
    const content = await readFile(filePath);
    res.writeHead(200, { "Content-Type": contentType });
    res.end(content);
  } catch {
    res.writeHead(404).end("Not Found");
  }
}
// API: 获取系统状态
async function getSystemStatus() {
  let totalJobs = 0;
  let successJobs = 0;
  let failedJobs = 0;
  
  const jobsDir = path.join(PROJECT_ROOT, "data", "jobs");
  try {
    if (existsSync(jobsDir)) {
      const names = readdirSync(jobsDir).filter(n => n.startsWith("job_"));
      totalJobs = names.length;
      for (const name of names) {
        const reportPath = path.join(jobsDir, name, "output", "report.json");
        if (existsSync(reportPath)) {
          try {
            const content = await readFile(reportPath, "utf-8");
            const report = JSON.parse(content);
            if (report.success) successJobs++;
            else failedJobs++;
          } catch { failedJobs++; }
        }
      }
    }
  } catch {}
  
  return {
    totalJobs,
    successJobs,
    failedJobs,
    projectRoot: PROJECT_ROOT,
    pipelineExists: existsSync(path.join(PROJECT_ROOT, "app", "pipeline", "run_pipeline.py"))
  };
}
// API: 获取作业列表
async function getJobsList() {
  const jobs = [];
  const jobsDir = path.join(PROJECT_ROOT, "data", "jobs");
  
  try {
    if (existsSync(jobsDir)) {
      const names = readdirSync(jobsDir)
        .filter(name => name.startsWith("job_"))
        .sort()
        .reverse()
        .slice(0, 30);
      
      for (const name of names) {
        const jobDir = path.join(jobsDir, name);
        const stat = statSync(jobDir);
        const hasOutput = existsSync(path.join(jobDir, "output"));
        const hasVideo = existsSync(path.join(jobDir, "output", "final.mp4")) || 
                        existsSync(path.join(jobDir, "output", "final_with_subtitle.mp4"));
        const hasReport = existsSync(path.join(jobDir, "output", "report.json"));
        
        let status = "unknown";
        if (hasReport) {
          try {
            const reportContent = await readFile(path.join(jobDir, "output", "report.json"), "utf-8");
            const report = JSON.parse(reportContent);
            status = report.success ? "success" : "failed";
          } catch { status = "unknown"; }
        }
        
        jobs.push({
          id: name,
          created: stat.birthtime || stat.mtime,
          status,
          hasVideo,
          hasReport,
          size: stat.size
        });
      }
    }
  } catch (e) {
    console.error("读取作业列表失败:", e);
  }
  
  return { jobs };
}
// API: 获取作业详情
async function getJobReport(jobId) {
  const reportPath = path.join(PROJECT_ROOT, "data", "jobs", jobId, "output", "report.json");
  const finalReportPath = path.join(PROJECT_ROOT, "data", "jobs", jobId, "reports", "final_report.md");
  const userSummaryPath = path.join(PROJECT_ROOT, "data", "jobs", jobId, "reports", "user_summary.md");
  
  const result = { jobId, exists: false };
  
  try {
    const reportContent = await readFile(reportPath, "utf-8");
    result.report = JSON.parse(reportContent);
    result.exists = true;
  } catch {}
  
  try {
    result.finalReport = await readFile(finalReportPath, "utf-8");
  } catch {}
  
  try {
    result.userSummary = await readFile(userSummaryPath, "utf-8");
  } catch {}
  
  // 检查输出视频
  const outputDir = path.join(PROJECT_ROOT, "data", "jobs", jobId, "output");
  const videos = [];
  try {
    if (existsSync(outputDir)) {
      const files = readdirSync(outputDir);
      for (const file of files) {
        if (file.endsWith(".mp4")) {
          const stat = statSync(path.join(outputDir, file));
          videos.push({ name: file, size: stat.size });
        }
      }
    }
  } catch {}
  result.videos = videos;
  
  return result;
}
// 创建服务器
const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  
  // CORS
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") {
    res.writeHead(204);
    res.end();
    return;
  }
  try {
    // API: 系统状态
    if (req.method === "GET" && url.pathname === "/api/system/status") {
      const data = await getSystemStatus();
      return sendJSON(res, data);
    }
    // API: 作业列表
    if (req.method === "GET" && url.pathname === "/api/jobs") {
      const data = await getJobsList();
      return sendJSON(res, data);
    }
    // API: 作业详情
    if (req.method === "GET" && url.pathname.startsWith("/api/jobs/")) {
      const jobId = url.pathname.replace("/api/jobs/", "");
      const data = await getJobReport(jobId);
      return sendJSON(res, data);
    }
    // API: Pipeline步骤
    if (req.method === "GET" && url.pathname === "/api/pipeline/steps") {
      const steps = [
        { id: "01_create_job", name: "创建任务", description: "创建新的剪辑任务并初始化工作目录" },
        { id: "02_media_ingest", name: "媒体导入", description: "导入视频/音频素材并生成媒体清单" },
        { id: "03_clip_analysis", name: "片段分析", description: "分析每个视频片段的关键帧和元数据" },
        { id: "04_asr_transcription", name: "ASR语音识别", description: "自动语音识别，将音频转为文字" },
        { id: "05_segment_database", name: "片段数据库", description: "构建片段索引数据库用于匹配" },
        { id: "06_cut_candidate_detection", name: "裁剪候选检测", description: "检测可能的裁剪候选区域" },
        { id: "07_cut_plan_generation", name: "裁剪计划生成", description: "根据脚本生成智能裁剪计划" },
        { id: "08_cut_plan_confirmation", name: "裁剪计划确认", description: "确认并优化裁剪计划" },
        { id: "09_timeline_building", name: "时间线构建", description: "构建视频时间线和渲染清单" },
        { id: "10_subtitle_remap", name: "字幕重映射", description: "将字幕映射到最终时间线" },
        { id: "11_render_no_subtitle", name: "无字幕渲染", description: "渲染不带字幕的纯净视频" },
        { id: "12_export_subtitles", name: "字幕导出", description: "导出SRT/ASS格式字幕文件" },
        { id: "13_render_with_subtitle", name: "带字幕渲染", description: "渲染带字幕的最终视频" },
        { id: "14_quality_check", name: "质量检查", description: "检查视频质量和口吃检测" },
        { id: "15_final_report", name: "最终报告", description: "生成完整的剪辑报告" }
      ];
      return sendJSON(res, { steps });
    }
    // 静态文件
    if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
      const filePath = path.join(__dirname, "index.html");
      return sendFile(res, filePath, "text/html; charset=utf-8");
    }
    if (req.method === "GET" && url.pathname === "/icon.svg") {
      const filePath = path.join(__dirname, "icon.svg");
      return sendFile(res, filePath, "image/svg+xml");
    }
    res.writeHead(404).end("Not Found");
  } catch (err) {
    console.error("Server error:", err);
    sendJSON(res, { error: err.message }, 500);
  }
});
server.listen(0, () => {
  const port = server.address().port;
  console.log(JSON.stringify({ "type": "http_start", "port": port }));
});