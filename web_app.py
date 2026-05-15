"""
B站评论区 AI 分析工具 - Web 版
支持扫码登录B站获取全部评论
"""

import json
import threading
import time
import base64
import io
from flask import Flask, request, jsonify, render_template_string, session
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer

app = Flask(__name__)
app.secret_key = "bilibili-analyzer-secret-key-2024"

# 分析状态（用于进度显示）
analysis_status = {"step": "waiting", "progress": 0}

# 全局扫码登录状态
qr_status = {"qrcode_key": "", "status": "idle"}


# ========== HTML 模板 ==========

HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>B站评论分析器</title>
    <script src="https://cdn.jsdelivr.net/npm/qrcodejs@1.0.0/qrcode.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #fb7299 0%, #00a1d6 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 860px; margin: 0 auto; }
        .card {
            background: white;
            border-radius: 16px;
            padding: 30px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.15);
            margin-bottom: 20px;
        }
        h1 {
            text-align: center;
            color: white;
            font-size: 28px;
            margin-bottom: 20px;
            text-shadow: 0 2px 10px rgba(0,0,0,0.2);
        }
        h1 small {
            display: block;
            font-size: 14px;
            font-weight: normal;
            opacity: 0.8;
            margin-top: 5px;
        }

        /* 登录状态 */
        .login-status {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 16px;
            background: #f8f9fa;
            border-radius: 10px;
            margin-bottom: 15px;
            font-size: 14px;
        }
        .login-status .status-text { color: #666; }
        .login-status .status-text.logged-in { color: #4CAF50; font-weight: bold; }
        .login-btn {
            padding: 8px 20px;
            background: #00a1d6;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.3s;
        }
        .login-btn:hover { background: #0088b3; }
        .login-btn:disabled { background: #ccc; cursor: not-allowed; }
        .logout-btn {
            padding: 8px 20px;
            background: #ff4444;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
        }
        .logout-btn:hover { background: #cc0000; }

        /* 二维码弹窗 */
        .qr-overlay {
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.5);
            z-index: 1000;
            justify-content: center;
            align-items: center;
        }
        .qr-overlay.show { display: flex; }
        .qr-modal {
            background: white;
            border-radius: 16px;
            padding: 30px;
            text-align: center;
            max-width: 320px;
            width: 90%;
        }
        .qr-modal h3 { margin-bottom: 15px; color: #333; }
        .qr-modal p { font-size: 13px; color: #999; margin: 10px 0; }
        .qr-close {
            margin-top: 15px;
            padding: 8px 24px;
            background: #f0f0f0;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
        }
        .qr-close:hover { background: #e0e0e0; }
        #qrContainer {
            display: flex;
            justify-content: center;
            margin: 10px 0;
            min-height: 180px;
        }
        .qr-tip {
            font-size: 14px;
            color: #00a1d6;
            margin: 10px 0;
        }

        /* 链接输入 */
        .input-group {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }
        .input-group input {
            flex: 1;
            padding: 14px 18px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 16px;
            outline: none;
            transition: border-color 0.3s;
        }
        .input-group input:focus { border-color: #fb7299; }
        .input-group button {
            padding: 14px 30px;
            background: #fb7299;
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            cursor: pointer;
            transition: all 0.3s;
            white-space: nowrap;
        }
        .input-group button:hover { background: #e8608a; }
        .input-group button:disabled { background: #ccc; cursor: not-allowed; }

        .radio-group {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
            flex-wrap: wrap;
        }
        .radio-group label {
            display: flex;
            align-items: center;
            gap: 5px;
            padding: 8px 16px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.3s;
            font-size: 14px;
        }
        .radio-group label:hover { border-color: #00a1d6; }
        .radio-group input[type="radio"] { display: none; }
        .radio-group label:has(input:checked) {
            border-color: #fb7299;
            background: #fff0f5;
        }

        .section-label {
            font-size: 14px;
            font-weight: bold;
            color: #555;
            margin-bottom: 10px;
        }
        .checkbox-group {
            display: flex;
            gap: 8px;
            margin-bottom: 10px;
            flex-wrap: wrap;
        }
        .checkbox-group label {
            display: flex;
            align-items: center;
            gap: 5px;
            padding: 8px 14px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.3s;
            font-size: 13px;
            user-select: none;
        }
        .checkbox-group label:hover { border-color: #00a1d6; }
        .checkbox-group input[type="checkbox"] { display: none; }
        .checkbox-group label:has(input:checked) {
            border-color: #00a1d6;
            background: #e8f4ff;
        }

        .custom-focus {
            display: flex;
            gap: 8px;
            margin-bottom: 15px;
        }
        .custom-focus input {
            flex: 1;
            padding: 10px 14px;
            border: 2px dashed #ccc;
            border-radius: 8px;
            font-size: 14px;
            outline: none;
        }
        .custom-focus input:focus { border-color: #00a1d6; border-style: solid; }

        .loading {
            display: none;
            text-align: center;
            padding: 40px 20px;
        }
        .loading.show { display: block; }
        .spinner {
            width: 50px;
            height: 50px;
            border: 4px solid #f0f0f0;
            border-top-color: #fb7299;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 15px;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        .progress-bar-container {
            width: 100%;
            height: 6px;
            background: #f0f0f0;
            border-radius: 3px;
            margin: 15px 0;
            overflow: hidden;
        }
        .progress-bar-fill {
            height: 100%;
            background: linear-gradient(90deg, #fb7299, #00a1d6);
            border-radius: 3px;
            width: 0%;
            transition: width 0.3s ease;
        }

        .steps {
            text-align: left;
            max-width: 400px;
            margin: 15px auto 0;
        }
        .step-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 12px;
            border-radius: 8px;
            font-size: 13px;
            color: #ccc;
            transition: all 0.3s;
        }
        .step-item.active { color: #333; background: #f5f5f5; }
        .step-item.done { color: #4CAF50; }
        .step-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #e0e0e0;
            flex-shrink: 0;
        }
        .step-item.active .step-dot {
            background: #fb7299;
            box-shadow: 0 0 6px rgba(251,114,153,0.5);
            animation: pulse 1s infinite;
        }
        .step-item.done .step-dot { background: #4CAF50; }
        @keyframes pulse {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.2); }
        }

        .error {
            display: none;
            background: #fff0f0;
            border: 1px solid #ff4444;
            color: #cc0000;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 15px;
            font-size: 14px;
        }
        .error.show { display: block; }

        .result { display: none; }
        .result.show { display: block; }

        .section-title {
            font-size: 18px;
            font-weight: bold;
            margin: 20px 0 12px;
            padding-bottom: 8px;
            border-bottom: 2px solid #f0f0f0;
        }

        .sentiment-bar {
            display: flex;
            height: 30px;
            border-radius: 15px;
            overflow: hidden;
            margin: 10px 0;
        }
        .sentiment-bar .pos { background: #4CAF50; }
        .sentiment-bar .neg { background: #f44336; }
        .sentiment-bar .neu { background: #FFC107; }

        .keyword-list {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin: 10px 0;
        }
        .keyword-tag {
            padding: 6px 14px;
            background: #f0f8ff;
            border: 1px solid #d0e8ff;
            border-radius: 20px;
            font-size: 14px;
        }
        .keyword-tag .count {
            color: #999;
            font-size: 12px;
            margin-left: 4px;
        }

        .topic-item, .concern-item, .suggestion-item {
            padding: 10px 14px;
            background: #f8f9fa;
            border-radius: 8px;
            margin-bottom: 8px;
            font-size: 14px;
            line-height: 1.5;
        }

        .video-info {
            background: linear-gradient(135deg, #f8f9fa, #e8f4f8);
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 15px;
            font-size: 14px;
        }

        .report-content {
            background: #fafbfc;
            border: 1px solid #e8eaed;
            border-radius: 12px;
            padding: 24px;
            margin: 10px 0;
            font-size: 15px;
            line-height: 1.8;
            color: #333;
            white-space: pre-wrap;
        }
        .report-content h3 {
            margin: 20px 0 10px;
            color: #222;
            font-size: 17px;
        }
        .report-content h4 {
            margin: 16px 0 8px;
            color: #444;
            font-size: 15px;
        }
        .report-content p { margin-bottom: 10px; }
        .report-placeholder {
            text-align: center;
            color: #ccc;
            padding: 30px;
            font-size: 14px;
        }

        .footer {
            text-align: center;
            color: rgba(255,255,255,0.7);
            font-size: 12px;
            margin-top: 20px;
        }

        @media (max-width: 600px) {
            .input-group { flex-direction: column; }
            .input-group button { width: 100%; }
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>
            🎬 B站评论分析器
            <small>爬取评论 > AI 分析 > 生成报告</small>
        </h1>

        <div class="card">
            <!-- API Key 输入 -->
            <div class="section-label">🔑 DeepSeek API Key（<a href="https://platform.deepseek.com/api_keys" target="_blank" style="color:#00a1d6;">去获取</a>）</div>
            <div class="input-group">
                <input type="password" id="apiKeyInput" placeholder="sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" autocomplete="off" />
                <button id="toggleApiKey" class="login-btn" onclick="toggleApiKeyVisible()" style="padding:14px 16px;white-space:nowrap;">👁️ 显示</button>
            </div>
            <p style="font-size:12px;color:#999;margin:-10px 0 15px;">你的 API Key 仅用于本次分析，不会存储或上传到任何服务器</p>

            <!-- 登录状态 -->
            <div class="login-status">
                <span id="loginText" class="status-text">🔓 未登录（仅爬取热评，扫码可获更多评论）</span>
                <button id="loginBtn" class="login-btn" onclick="showQR()">📱 扫码登录</button>
                <button id="logoutBtn" class="logout-btn" style="display:none;" onclick="logout()">退出</button>
            </div>

            <div class="input-group">
                <input type="url" id="urlInput" placeholder="粘贴B站视频链接，例如：https://www.bilibili.com/video/BV1Mx5T6zERK/" />
                <button id="analyzeBtn" onclick="startAnalyze()">🚀 开始分析</button>
            </div>

            <div class="section-label">📄 爬取深度</div>
            <div class="radio-group">
                <label><input type="radio" name="pages" value="3"><span>3页 (快速)</span></label>
                <label><input type="radio" name="pages" value="10" checked><span>10页 (推荐)</span></label>
                <label><input type="radio" name="pages" value="20"><span>20页 (深度)</span></label>
            </div>

            <div class="section-label">📝 报告侧重方向（可多选）</div>
            <div class="checkbox-group" id="focusGroup">
                <label><input type="checkbox" value="content" checked><span>📺 内容质量</span></label>
                <label><input type="checkbox" value="up_performance" checked><span>🎤 UP主表现</span></label>
                <label><input type="checkbox" value="emotion"><span>💓 观众情感</span></label>
                <label><input type="checkbox" value="improvement"><span>🔧 改进建议</span></label>
                <label><input type="checkbox" value="insight"><span>🔍 现象洞察</span></label>
            </div>

            <div class="custom-focus">
                <input type="text" id="customFocus" placeholder="✏️ 自定义分析方向（选填，例如：视频的搞笑程度、观众评价等）" />
            </div>

            <div class="error" id="errorMsg"></div>

            <!-- 加载动画 -->
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p id="loadingText">🤖 AI 正在分析中...</p>
                <div class="progress-bar-container">
                    <div class="progress-bar-fill" id="progressFill"></div>
                </div>
                <div class="steps" id="stepsContainer">
                    <div class="step-item" data-step="1"><div class="step-dot"></div>🔗 解析视频链接</div>
                    <div class="step-item" data-step="2"><div class="step-dot"></div>🕷️ 爬取评论区</div>
                    <div class="step-item" data-step="3"><div class="step-dot"></div>📊 统计关键词</div>
                    <div class="step-item" data-step="4"><div class="step-dot"></div>📈 情感分析（真实统计）</div>
                    <div class="step-item" data-step="5"><div class="step-dot"></div>🤖 AI 分析话题与建议</div>
                    <div class="step-item" data-step="6"><div class="step-dot"></div>📝 生成分析报告</div>
                    <div class="step-item" data-step="7"><div class="step-dot"></div>✅ 分析完成！</div>
                </div>
            </div>

            <!-- 结果 -->
            <div class="result" id="result">
                <div class="video-info" id="videoInfo"></div>

                <div class="section-title">📄 分析报告</div>
                <div class="report-content" id="reportContent">
                    <div class="report-placeholder">报告生成中...</div>
                </div>

                <div class="section-title">📈 共 <span id="totalComments">0</span> 条评论</div>

                <div class="section-title">💬 情感倾向（snownlp 真实统计）</div>
                <div id="sentimentLabels" style="display:flex;justify-content:space-between;font-size:13px;color:#666;"></div>
                <div class="sentiment-bar" id="sentimentBar"></div>

                <div class="section-title">💡 观众高频想法统计（AI分类）</div>
                <div id="opinionList"></div>

                <div class="section-title">🔑 高频关键词 Top 15（jieba 词频参考）</div>
                <div class="keyword-list" id="keywordList"></div>

                <div class="section-title">🔥 热门话题（AI分析）</div>
                <div id="topicList"></div>

                <div class="section-title">🎯 用户关注点（AI分析）</div>
                <div id="concernList"></div>

                <div class="section-title">💡 改进建议（AI分析）</div>
                <div id="suggestionList"></div>
            </div>
        </div>

        <div class="footer">Powered by DeepSeek API + jieba + snownlp</div>
    </div>

    <!-- 二维码弹窗 -->
    <div class="qr-overlay" id="qrOverlay">
        <div class="qr-modal">
            <h3>📱 B站扫码登录</h3>
            <p>打开B站手机App扫描下方二维码</p>
            <div id="qrContainer"></div>
            <p class="qr-tip" id="qrTip">等待扫码...</p>
            <button class="qr-close" onclick="closeQR()">取消</button>
        </div>
    </div>

    <script>
        let statusTimer = null;
        let qrTimer = null;
        let isLoggedIn = false;

        // ========== 登录相关 ==========

        function showQR() {
            document.getElementById('qrOverlay').classList.add('show');
            document.getElementById('qrTip').textContent = '⏳ 正在生成二维码...';

            fetch('/qr_login', { method: 'POST' })
                .then(function(r) { return r.json(); })
                .then(function(data) {
                    if (data.error) {
                        document.getElementById('qrTip').textContent = '❌ ' + data.error;
                        return;
                    }
                    // 生成二维码
                    document.getElementById('qrContainer').innerHTML = '';
                    new QRCode(document.getElementById('qrContainer'), {
                        text: data.url,
                        width: 180,
                        height: 180
                    });
                    document.getElementById('qrTip').textContent = '⏳ 请打开B站App扫码...';

                    // 轮询登录状态
                    qrTimer = setInterval(function() {
                        fetch('/qr_poll?key=' + data.qrcode_key)
                            .then(function(r) { return r.json(); })
                            .then(function(status) {
                                if (status.status === 'scanning') {
                                    document.getElementById('qrTip').textContent = '👆 请用B站App扫码';
                                } else if (status.status === 'confirmed') {
                                    document.getElementById('qrTip').textContent = '✅ 已扫码！正在登录...';
                                } else if (status.status === 'success') {
                                    document.getElementById('qrTip').textContent = '🎉 登录成功！';
                                    clearInterval(qrTimer);
                                    qrTimer = null;
                                    updateLoginUI(true);
                                    setTimeout(closeQR, 1500);
                                } else if (status.status === 'expired') {
                                    document.getElementById('qrTip').textContent = '❌ 二维码已过期，请重试';
                                    clearInterval(qrTimer);
                                    qrTimer = null;
                                }
                            });
                    }, 1000);
                })
                .catch(function(err) {
                    document.getElementById('qrTip').textContent = '❌ 错误: ' + err.message;
                });
        }

        function closeQR() {
            document.getElementById('qrOverlay').classList.remove('show');
            if (qrTimer) {
                clearInterval(qrTimer);
                qrTimer = null;
            }
        }

        function logout() {
            fetch('/qr_logout', { method: 'POST' })
                .then(function(r) { return r.json(); })
                .then(function() {
                    updateLoginUI(false);
                });
        }

        function updateLoginUI(loggedIn) {
            isLoggedIn = loggedIn;
            if (loggedIn) {
                document.getElementById('loginText').className = 'status-text logged-in';
                document.getElementById('loginText').textContent = '🔒 已登录B站（可获取全部评论）';
                document.getElementById('loginBtn').style.display = 'none';
                document.getElementById('logoutBtn').style.display = 'inline-block';
            } else {
                document.getElementById('loginText').className = 'status-text';
                document.getElementById('loginText').textContent = '🔓 未登录（仅爬取热评，扫码可获更多评论）';
                document.getElementById('loginBtn').style.display = 'inline-block';
                document.getElementById('logoutBtn').style.display = 'none';
            }
        }

        // ========== API Key 显示切换 ==========

        function toggleApiKeyVisible() {
            var input = document.getElementById('apiKeyInput');
            var btn = document.getElementById('toggleApiKey');
            if (input.type === 'password') {
                input.type = 'text';
                btn.textContent = '🙈 隐藏';
            } else {
                input.type = 'password';
                btn.textContent = '👁️ 显示';
            }
        }

        // 启动时检查登录状态
        function checkLogin() {
            fetch('/qr_status')
                .then(function(r) { return r.json(); })
                .then(function(data) {
                    if (data.logged_in) updateLoginUI(true);
                });
        }

        // ========== 进度更新 ==========

        function getSelectedFocuses() {
            var checks = document.querySelectorAll('#focusGroup input:checked');
            var result = [];
            checks.forEach(function(c) { result.push(c.value); });
            return result;
        }

        async function startAnalyze() {
            var url = document.getElementById('urlInput').value.trim();
            if (!url) {
                showError('请先粘贴B站视频链接！');
                return;
            }

            var pages = document.querySelector('input[name="pages"]:checked').value;
            var focuses = getSelectedFocuses();
            var customFocus = document.getElementById('customFocus').value.trim();

            if (focuses.length === 0 && !customFocus) {
                showError('请至少选择一个报告侧重方向，或填写自定义方向！');
                return;
            }

            hideError();
            document.getElementById('result').classList.remove('show');
            document.getElementById('loading').classList.add('show');
            document.getElementById('analyzeBtn').disabled = true;

            document.querySelectorAll('.step-item').forEach(function(item) {
                item.classList.remove('active', 'done');
            });
            document.querySelector('.step-item[data-step="1"]').classList.add('active');
            document.getElementById('progressFill').style.width = '0%';
            document.getElementById('loadingText').textContent = '🔗 正在解析视频链接...';

            try {
                statusTimer = setInterval(pollStatus, 1000);

                var resp = await fetch('/analyze', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        url: url,
                        pages: parseInt(pages),
                        focuses: focuses,
                        custom_focus: customFocus,
                        api_key: document.getElementById('apiKeyInput').value.trim()
                    })
                });

                var data = await resp.json();

                if (statusTimer) {
                    clearInterval(statusTimer);
                    statusTimer = null;
                }

                if (data.error) {
                    showError(data.error);
                    return;
                }

                renderResult(data);

            } catch (err) {
                showError('网络错误：' + err.message);
            } finally {
                document.getElementById('loading').classList.remove('show');
                document.getElementById('analyzeBtn').disabled = false;
                if (statusTimer) {
                    clearInterval(statusTimer);
                    statusTimer = null;
                }
            }
        }

        async function pollStatus() {
            try {
                var resp = await fetch('/status');
                var status = await resp.json();

                var stepMap = {
                    'waiting': [1, 0],
                    'parsing': [1, 5],
                    'fetching': [2, 20],
                    'keywords': [3, 35],
                    'sentiment': [4, 50],
                    'ai_analyze': [5, 65],
                    'ai_report': [6, 80],
                    'done': [7, 100]
                };

                var info = stepMap[status.step] || [1, 0];
                var stepNum = info[0];
                var progress = info[1];

                document.querySelectorAll('.step-item').forEach(function(item) {
                    var s = parseInt(item.dataset.step);
                    item.classList.remove('active', 'done');
                    if (s < stepNum) item.classList.add('done');
                    else if (s === stepNum) item.classList.add('active');
                });

                document.getElementById('progressFill').style.width = progress + '%';
                document.getElementById('loadingText').textContent = status.step_text || '处理中...';

            } catch(e) {}
        }

        // ========== 渲染结果 ==========

        function renderResult(data) {
            var result = data.analysis;
            var video = data.video;

            document.getElementById('result').classList.add('show');

            document.getElementById('videoInfo').innerHTML =
                '<strong>🎬 ' + video.title + '</strong><br>' +
                '<span style="color:#999;font-size:13px;">BV号: ' + video.bvid + '</span>';

            var report = result['报告'] || '';
            if (report) {
                document.getElementById('reportContent').innerHTML = report;
            } else {
                document.getElementById('reportContent').innerHTML = '<div class="report-placeholder">未生成报告</div>';
            }

            document.getElementById('totalComments').textContent = result['分析评论总数'] || 0;

            var sent = result['情感分析'] || {};
            var pos = sent['正面'] || 0;
            var neg = sent['负面'] || 0;
            var neu = sent['中性'] || 0;

            document.getElementById('sentimentLabels').innerHTML =
                '<span>😊 正面 ' + pos + '%</span>' +
                '<span>😐 中性 ' + neu + '%</span>' +
                '<span>😡 负面 ' + neg + '%</span>';

            document.getElementById('sentimentBar').innerHTML =
                '<div class="pos" style="width:' + pos + '%"></div>' +
                '<div class="neu" style="width:' + neu + '%"></div>' +
                '<div class="neg" style="width:' + neg + '%"></div>';

            var keywords = result['关键词'] || [];
            document.getElementById('keywordList').innerHTML = keywords.map(function(kw) {
                var freq = kw['次数'] || 0;
                return '<span class="keyword-tag">' + kw['词'] + ' <span class="count">' + freq + '次</span></span>';
            }).join('');

            // ⬇️ 新增：渲染观点统计
            var opinions = result['观点统计'] || [];
            if (opinions.length > 0) {
                var html = '<div style="display:flex;flex-direction:column;gap:12px;">';
                opinions.forEach(function(o) {
                    var pct = o['占比'] || 0;
                    var barWidth = Math.min(pct * 3, 100);
                    html += '<div style="background:#f8f9fa;border-radius:10px;padding:12px 16px;">';
                    html += '<div style="display:flex;justify-content:space-between;margin-bottom:6px;">';
                    html += '<strong>' + o['观点'] + '</strong>';
                    html += '<span style="color:#999;">' + o['数量'] + '条 / ' + pct + '%</span>';
                    html += '</div>';
                    html += '<div style="height:6px;background:#eee;border-radius:3px;overflow:hidden;">';
                    html += '<div style="height:100%;width:' + barWidth + '%;background:linear-gradient(90deg,#fb7299,#00a1d6);border-radius:3px;"></div>';
                    html += '</div>';
                    if (o['典型评论']) {
                        html += '<div style="font-size:13px;color:#888;margin-top:6px;">💬 "' + o['典型评论'] + '"</div>';
                    }
                    html += '</div>';
                });
                html += '</div>';
                document.getElementById('opinionList').innerHTML = html;
            } else {
                document.getElementById('opinionList').innerHTML = '<div style="color:#999;">AI观点分类失败或暂无数据</div>';
            }

            var topics = result['热门话题'] || [];
            document.getElementById('topicList').innerHTML = topics.map(function(t) {
                return '<div class="topic-item">🔥 ' + t + '</div>';
            }).join('') || '<div style="color:#999;">暂无数据</div>';

            var concerns = result['用户关注点'] || [];
            document.getElementById('concernList').innerHTML = concerns.map(function(c) {
                return '<div class="concern-item">🎯 ' + c + '</div>';
            }).join('') || '<div style="color:#999;">暂无数据</div>';

            var suggestions = result['改进建议'] || [];
            document.getElementById('suggestionList').innerHTML = suggestions.map(function(s) {
                return '<div class="suggestion-item">💡 ' + s + '</div>';
            }).join('') || '<div style="color:#999;">暂无数据</div>';

            document.getElementById('result').scrollIntoView({ behavior: 'smooth' });
        }

        function showError(msg) {
            var el = document.getElementById('errorMsg');
            el.textContent = '❌ ' + msg;
            el.classList.add('show');
        }
        function hideError() {
            document.getElementById('errorMsg').classList.remove('show');
        }

        document.getElementById('urlInput').addEventListener('keydown', function(e) {
            if (e.key === 'Enter') startAnalyze();
        });

        // 页面加载完成后延迟检查登录状态（避免首次加载卡顿）
        setTimeout(checkLogin, 100);
        // 首次加载时确保页面交互流畅
        document.addEventListener('DOMContentLoaded', function() {
            // 预设单选按钮默认状态（避免初次渲染异常）
            document.querySelector('input[name="pages"][value="10"]').checked = true;
        });
    </script>
</body>
</html>
"""


# ========== 全局状态 ==========

# 扫码登录状态（带B站Cookie）
fetcher_global = BilibiliCommentFetcher()
qr_login_key = ""  # 当前二维码key
is_logged_in = False


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/qr_login", methods=["POST"])
def qr_login():
    """生成二维码"""
    try:
        data = fetcher_global.login_by_qrcode()
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)})


@app.route("/qr_poll")
def qr_poll():
    """轮询扫码登录状态"""
    global is_logged_in, fetcher_global

    key = request.args.get("key", "")
    if not key:
        return jsonify({"status": "error", "message": "缺少key参数"})

    try:
        result = fetcher_global.check_qrcode_login(key)
        if result["status"] == "success":
            # 登录成功！先尝试从返回的cookies_raw设置
            cookies_raw = result.get("cookies_raw", "")
            if cookies_raw:
                fetcher_global.set_cookie(cookies_raw)
                is_logged_in = True
                print(f"✅ B站登录成功! Cookie: {cookies_raw[:50]}...")
            else:
                # 从Session的cookie jar提取
                cookies = fetcher_global.session.cookies.get_dict()
                cookie_str = "; ".join([f"{k}={v}" for k, v in cookies.items()])
                if cookie_str:
                    fetcher_global.set_cookie(cookie_str)
                    is_logged_in = True
                    print(f"✅ B站登录成功! Cookie: {cookie_str[:50]}...")
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})


@app.route("/qr_logout", methods=["POST"])
def qr_logout():
    """退出登录"""
    global is_logged_in, fetcher_global
    is_logged_in = False
    fetcher_global = BilibiliCommentFetcher()  # 重置Session
    return jsonify({"status": "ok"})


@app.route("/qr_status")
def qr_status():
    """查看当前登录状态"""
    return jsonify({"logged_in": is_logged_in})


@app.route("/analyze", methods=["POST"])
def analyze():
    global fetcher_global, is_logged_in

    data = request.get_json()
    url = data.get("url", "").strip()
    pages = data.get("pages", 10)
    focuses = data.get("focuses", ["content", "up_performance"])
    custom_focus = data.get("custom_focus", "")
    user_api_key = data.get("api_key", "").strip()

    if not url:
        return jsonify({"error": "请提供B站视频链接"})

    if not user_api_key:
        return jsonify({"error": "请先在页面顶部填写你的 DeepSeek API Key！"})

    try:
        # 1. 爬取评论
        analysis_status["step"] = "fetching"
        analysis_status["step_text"] = "🕷️ 正在爬取评论区..."

        # 统一使用main API（可靠稳定）
        # 已登录时用fetcher_global（带Cookie），未登录时创建新实例
        if is_logged_in and fetcher_global.cookie:
            print(f"🔑 已登录B站，使用Cookie翻页爬取 {pages}x20 条评论...")
            bvid = fetcher_global.extract_bvid(url)
            comments_data = fetcher_global.get_all_comments(bvid, max_pages=pages)
        else:
            print(f"🔓 未登录，使用main API...")
            fetcher = BilibiliCommentFetcher()
            comments_data = fetcher.fetch_by_url(url, max_pages=pages)

        if not comments_data.get("comments"):
            return jsonify({"error": "未获取到任何评论，请检查链接是否正确"})

        print(f"📊 共爬取 {len(comments_data['comments'])} 条评论 (x/v2/reply/main)")

        # 2. 关键词统计（使用用户提供的API Key）
        analysis_status["step"] = "keywords"
        analysis_status["step_text"] = "📊 正在统计关键词（jieba 分词）..."
        analyzer = DeepSeekAnalyzer(api_key=user_api_key)
        comment_texts = [c["content"] for c in comments_data["comments"] if c.get("content")]
        keywords = analyzer.extract_keywords(comment_texts, top_n=15)

        # 3. 情感分析（snownlp 真实统计）
        analysis_status["step"] = "sentiment"
        analysis_status["step_text"] = "📈 正在计算情感倾向（snownlp 真实统计）..."
        real_sentiment = analyzer.analyze_sentiment_real(comment_texts)
        time.sleep(0.2)

        # 4. AI观点分类统计（新增！替代纯词频）
        analysis_status["step"] = "ai_analyze"
        analysis_status["step_text"] = "🧠 正在分类评论观点（AI分析）..."
        opinions = analyzer.classify_opinions(comment_texts)

        # 5. AI 分析话题和建议
        analysis_status["step"] = "ai_analyze"
        analysis_status["step_text"] = "🤖 正在调用 DeepSeek 分析话题和建议..."
        ai_result = analyzer.analyze_topics_and_suggestions(comment_texts, comments_data["title"])

        # 6. 生成报告
        analysis_status["step"] = "ai_report"
        analysis_status["step_text"] = "📝 正在生成分析报告..."
        if focuses:
            report = analyzer.generate_report(
                comment_texts, comments_data["title"], keywords, focuses,
                custom_focus, real_sentiment, opinions
            )
        else:
            report = ""

        # 6. 完成
        analysis_status["step"] = "done"
        analysis_status["step_text"] = "✅ 分析完成！"

        result = {
            "关键词": keywords,
            "观点统计": opinions,  # 新增AI观点分类统计
            "情感分析": real_sentiment,
            "热门话题": ai_result.get("热门话题", []),
            "用户关注点": ai_result.get("用户关注点", []),
            "改进建议": ai_result.get("改进建议", []),
            "分析评论总数": len(comment_texts),
            "报告": report,
        }

        return jsonify({
            "video": {
                "title": comments_data["title"],
                "bvid": comments_data["bvid"],
            },
            "analysis": result
        })

    except ValueError as e:
        return jsonify({"error": str(e)})
    except Exception as e:
        return jsonify({"error": f"分析失败: {str(e)}"})


@app.route("/status")
def status():
    return jsonify(analysis_status)


def open_browser():
    import webbrowser
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:5000")


if __name__ == "__main__":
    print("=" * 50)
    print("  🎬 B站评论分析器 - Web 版")
    print("=" * 50)
    print("\n✅ 服务已启动！")
    print("📱 请在浏览器中打开: http://127.0.0.1:5000")
    print("\n💡 功能更新:")
    print("   📱 新增B站扫码登录 - 可获取全部评论")
    print("   📊 关键词 - jieba 真实词频统计")
    print("   📈 情感分析 - snownlp 真实情感评分")
    print("   🤖 话题/建议/报告 - DeepSeek AI 生成")
    print("\n💡 按 Ctrl+C 停止服务\n")

    threading.Thread(target=open_browser, daemon=True).start()
    app.run(debug=False, host="0.0.0.0", port=5000)
