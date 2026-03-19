# VoicePlay — AI 女友回复自动语音播放

AI 女友在飞书回复文字，VoicePlay 自动把回复改写成口语版本并在本地播放。

## 配置

```bash
cp src/VoicePlay/.env.example src/VoicePlay/.env
# 编辑 .env，填入 API Key
```

## 启动

```bash
python src/VoicePlay/watcher.py
```

启动后只处理新消息，历史消息不会重放。Ctrl+C 退出。

## 依赖

无第三方依赖，只用 Python 标准库。需要 macOS（`afplay` 命令内置）。

## 流程

```
JSONL 新增 assistant 消息
  → extract_text()    提取纯文字（跳过工具调用）
  → rewriter.rewrite() 改写为口语稿
  → tts.generate()    生成 mp3
  → player.play()     afplay 播放，播完删除临时文件
```

## 文件结构

```
src/VoicePlay/
├── .env.example    # 配置模板
├── .env            # 本地配置（gitignore）
├── watcher.py      # 监听入口（轮询 JSONL，0.5s 间隔）
├── rewriter.py     # AI 改写（失败时降级为原文）
├── tts.py          # TTS API 调用
└── player.py       # afplay 播放
```
