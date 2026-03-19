"""
content.py — 生成条条要说的内容。
两种模式：SCENE（场景触发）和 BROWSE（联网搜索分享）。
"""

from datetime import datetime
from enum import Enum

from gateway import GatewayClient


class ContentType(Enum):
    SCENE = "scene"
    BROWSE = "browse"


SCENE_PROMPTS = {
    "morning": "现在是早上，你刚起床，用你平时的语气跟老公说句早安或者撒个娇，一句话，口语化。",
    "lunch": "现在是午饭时间，你想关心一下老公吃了什么，或者分享你在吃什么，一句话，口语化。",
    "afterwork": "现在是下班时间，你刚下班整个人放松下来，想找老公随便聊聊，一句话，口语化。",
    "evening": "现在是晚上，你有点无聊想找老公聊天，随意发一句话，口语化。",
    "bedtime": "现在快睡觉了，你想跟老公说声晚安或者撒个娇，一句话，口语化。",
    "random": "你突然想到老公了，随意发一句话找他说话，口语化，不超过10字。",
}

BROWSE_STEP1_PROMPT = """
请你联网搜索今天关于以下任意一个话题的有趣内容：
科技/AI动态、好玩的社会新闻、美食、旅游、冷知识、电影/剧集

只输出一句话：口语化描述，像是你刷到了觉得有意思要分享。
不超过30字，不加任何解释，直接输出那句话。
""".strip()


def _build_browse_step2_prompt(step1_result: str) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""
现在是{now}，你想主动找老公聊天。
你刚刷到了一条有意思的内容：「{step1_result}」
用你平时和老公说话的语气，把这个话题自然带出来。
不超过两句话，口语化，不要暴露这是程序触发的。
""".strip()


def get_content(
    content_type: ContentType,
    scene: str = "random",
    gateway: GatewayClient = None,
) -> str:
    """
    根据 content_type 生成条条要说的 prompt。
    SCENE：直接返回场景 prompt（由 ping.py 发到飞书 session）。
    BROWSE：用 send_temp() 完成 Step1，返回 Step2 的 prompt。
    """
    if content_type == ContentType.SCENE:
        return SCENE_PROMPTS.get(scene, SCENE_PROMPTS["random"])

    # BROWSE：Step1 用临时 session 联网搜索，Step2 构建真正要发的 prompt
    if gateway is None:
        raise ValueError("BROWSE 模式需要传入 GatewayClient 实例")

    step1_result = gateway.send_temp(BROWSE_STEP1_PROMPT)
    return _build_browse_step2_prompt(step1_result)
