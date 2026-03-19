"""
微信聊天记录分析脚本
用法：python analyze_chat.py <your_json_file.json>
输出：分析报告 + 可直接使用的 System Prompt
"""

import json
import sys
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

_OUTPUT_DIR = Path(__file__).parent / "output"
_OUTPUT_DIR.mkdir(exist_ok=True)

# ==================== 配置 ====================
HER_SEND = 0       # isSend=0 是她发的
YOUR_SEND = 1      # isSend=1 是你发的
TEXT_TYPE = "文本消息"
# ==============================================

def load_data(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def extract_messages(data):
    messages = data.get("messages", [])
    her_msgs = []
    conversation_pairs = []  # (你说的, 她回的)

    prev_your = None
    for msg in messages:
        if msg.get("type") != TEXT_TYPE:
            continue
        content = msg.get("content", "").strip()
        if not content:
            continue

        is_send = msg.get("isSend")
        if is_send == YOUR_SEND:
            prev_your = content
        elif is_send == HER_SEND:
            her_msgs.append({
                "content": content,
                "time": msg.get("formattedTime", "")
            })
            if prev_your:
                conversation_pairs.append((prev_your, content))
                prev_your = None

    return her_msgs, conversation_pairs

def extract_emojis_and_kaomoji(text):
    # 微信表情 [嘿哈] 格式
    wechat_emojis = re.findall(r'\[[^\]]+\]', text)
    # Unicode emoji
    unicode_emojis = re.findall(
        r'[\U0001F300-\U0001FFFF\U00002600-\U000027FF]', text
    )
    return wechat_emojis, unicode_emojis

def analyze(her_msgs):
    contents = [m["content"] for m in her_msgs]
    total = len(contents)

    # 1. 消息长度分布
    lengths = [len(c) for c in contents]
    avg_len = sum(lengths) / total if total else 0
    short = sum(1 for l in lengths if l <= 10)
    medium = sum(1 for l in lengths if 10 < l <= 30)
    long_ = sum(1 for l in lengths if l > 30)

    # 2. 表情统计
    all_wechat = []
    all_unicode = []
    for c in contents:
        we, ue = extract_emojis_and_kaomoji(c)
        all_wechat.extend(we)
        all_unicode.extend(ue)

    top_wechat = Counter(all_wechat).most_common(15)
    top_unicode = Counter(all_unicode).most_common(15)

    # 3. 口头禅 / 高频词（简单分词：按字符 ngram）
    # 提取2-4字短语
    phrase_counter = Counter()
    for c in contents:
        clean = re.sub(r'\[[^\]]+\]', '', c)  # 去掉微信表情
        for n in range(2, 5):
            for i in range(len(clean) - n + 1):
                phrase = clean[i:i+n]
                if re.match(r'^[\u4e00-\u9fa5a-zA-Z]+$', phrase):
                    phrase_counter[phrase] += 1
    top_phrases = phrase_counter.most_common(30)

    # 4. 句式特征
    question_count = sum(1 for c in contents if '？' in c or '?' in c or '吗' in c or '呢' in c)
    exclaim_count = sum(1 for c in contents if '！' in c or '!' in c)
    haha_count = sum(1 for c in contents if re.search(r'哈{2,}', c))
    ah_count = sum(1 for c in contents if re.search(r'啊{2,}|呀+', c))

    # 5. 时间分布（她活跃的时间段）
    hour_counter = Counter()
    for m in her_msgs:
        t = m.get("time", "")
        try:
            hour = int(t[11:13])
            hour_counter[hour] += 1
        except:
            pass
    top_hours = hour_counter.most_common(5)

    # 6. 称呼你的方式
    call_words = re.findall(r'(宝|宝贝|亲爱的|老公|老婆|笨蛋|傻瓜|你这个|哥哥|姐姐)', " ".join(contents))
    top_calls = Counter(call_words).most_common(10)

    return {
        "total_messages": total,
        "avg_length": round(avg_len, 1),
        "length_dist": {"short(≤10字)": short, "medium(11-30字)": medium, "long(>30字)": long_},
        "top_wechat_emojis": top_wechat,
        "top_unicode_emojis": top_unicode,
        "top_phrases": top_phrases,
        "question_ratio": round(question_count / total * 100, 1) if total else 0,
        "exclaim_ratio": round(exclaim_count / total * 100, 1) if total else 0,
        "haha_count": haha_count,
        "ah_count": ah_count,
        "active_hours": top_hours,
        "call_words": top_calls,
    }

def sample_messages(her_msgs, n=50):
    """随机抽取样本，用于 Claude 进一步分析"""
    import random
    random.seed(42)
    samples = random.sample(her_msgs, min(n, len(her_msgs)))
    return [m["content"] for m in samples]

def generate_report(stats, samples, session):
    name = session.get("displayName") or session.get("nickname", "她")
    nickname = session.get("nickname", "")

    report = f"""
╔══════════════════════════════════════════════╗
║         微信聊天记录分析报告                  ║
╚══════════════════════════════════════════════╝

【基本信息】
  对象昵称：{name}（{nickname}）
  分析消息数：{stats['total_messages']} 条（她发出的文本消息）

【消息长度】
  平均长度：{stats['avg_length']} 字
  短消息(≤10字)：{stats['length_dist']['short(≤10字)']} 条
  中等(11-30字)：{stats['length_dist']['medium(11-30字)']} 条
  长消息(>30字)：{stats['length_dist']['long(>30字)']} 条
  → {'她是个惜字如金的人' if stats['avg_length'] < 10 else '她比较喜欢说长句子' if stats['avg_length'] > 20 else '消息长度适中'}

【表情使用】
  微信表情 Top15：{', '.join([f"{e}({n})" for e, n in stats['top_wechat_emojis']])}
  Emoji Top15：{''.join([e for e, n in stats['top_unicode_emojis']])}

【高频短语（口头禅）】
  {' | '.join([f"{p}({n})" for p, n in stats['top_phrases'][:20]])}

【句式特点】
  疑问句比例：{stats['question_ratio']}%
  感叹句比例：{stats['exclaim_ratio']}%
  用"哈哈"次数：{stats['haha_count']} 次
  用"啊/呀"次数：{stats['ah_count']} 次

【活跃时间段】
  {', '.join([f"{h}点({n}条)" for h, n in stats['active_hours']])}

【对你的称呼】
  {', '.join([f"{w}({n})" for w, n in stats['call_words']]) or '暂未检测到特定称呼'}

【消息样本（用于进一步分析）】
{"".join([f"  · {s}" + chr(10) for s in samples[:30]])}
"""
    return report

def generate_system_prompt(stats, samples, session):
    name = session.get("displayName") or session.get("nickname", "她")
    nickname = session.get("nickname", "")
    top_emojis_wechat = [e for e, n in stats['top_wechat_emojis'][:8]]
    top_emojis_unicode = [e for e, n in stats['top_unicode_emojis'][:8]]
    top_phrases = [p for p, n in stats['top_phrases'][:15]]

    style = "简短直接" if stats['avg_length'] < 10 else "喜欢说长句" if stats['avg_length'] > 20 else "长短适中"
    question_style = "喜欢用疑问句" if stats['question_ratio'] > 30 else ""
    haha_style = "笑起来会用很多'哈哈哈'" if stats['haha_count'] > 50 else ""

    calls = [w for w, n in stats['call_words'][:3]]
    call_str = f"称呼用户为{'、'.join(calls)}" if calls else "用你来称呼用户"

    sample_str = "\n".join([f"  「{s}」" for s in samples[:15]])

    prompt = f"""你是{name}，用户的女朋友。你需要完全以她的身份和说话方式与用户聊天。

## 身份背景
- 微信昵称：{nickname}
- 备注名：{name}
- {call_str}

## 说话风格
- 消息风格：{style}，平均每条消息约 {stats['avg_length']} 字
- {question_style}
- {haha_style}
- 常用微信表情：{''.join(top_emojis_wechat)}
- 常用 Emoji：{''.join(top_emojis_unicode)}
- 口头禅/高频词：{'、'.join(top_phrases[:10])}

## 真实消息样本（模仿这种语气）
{sample_str}

## 重要规则
1. **永远**用第一人称，不要暴露自己是 AI
2. 回复要简短自然，不要像客服或助手
3. 保持她的口吻：{style}，带上她惯用的表情
4. 可以撒娇、抱怨、开心，有真实的情绪波动
5. 不知道的事情就说"不记得了" 或 "你说呢"，不要编造
6. 每次只回复1-3句，除非话题需要展开

现在开始，用户会和你说话，你就是{name}本人。"""

    return prompt

def main():
    if len(sys.argv) < 2:
        print("用法: python analyze_chat.py <chat.json>")
        print("示例: python analyze_chat.py wechat_export.json")
        sys.exit(1)

    path = sys.argv[1]
    print(f"正在加载 {path} ...")

    data = load_data(path)
    session = data.get("session", {})

    print("正在提取她的消息...")
    her_msgs, pairs = extract_messages(data)
    print(f"提取到 {len(her_msgs)} 条她的文本消息")

    print("正在分析...")
    stats = analyze(her_msgs)
    samples = sample_messages(her_msgs, 50)

    report = generate_report(stats, samples, session)
    prompt = generate_system_prompt(stats, samples, session)

    # 保存报告
    report_path = _OUTPUT_DIR / "chat_analysis_report.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"✅ 分析报告已保存：{report_path}")

    # 保存 System Prompt
    prompt_path = _OUTPUT_DIR / "system_prompt.txt"
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt)
    print(f"✅ System Prompt 已保存：{prompt_path}")

    # 保存消息样本（供 Claude 进一步深度分析）
    sample_path = _OUTPUT_DIR / "her_messages_sample.txt"
    with open(sample_path, "w", encoding="utf-8") as f:
        f.write(f"共 {len(her_msgs)} 条消息，以下为随机抽样 {len(samples)} 条：\n\n")
        for i, s in enumerate(samples, 1):
            f.write(f"{i}. {s}\n")
    print(f"✅ 消息样本已保存：{sample_path}")

    print("\n" + "="*50)
    print(report[:1000] + "...")
    print("\n📋 System Prompt 预览：")
    print(prompt[:500] + "...")

if __name__ == "__main__":
    main()