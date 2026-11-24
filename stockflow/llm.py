"""LLM 客户端工厂：OpenAI 兼容协议统一接入（参考原项目 llm_clients/factory.py 简化版）。

quick 档给分析师/辩手/交易员（高频便宜），deep 档给两个裁决点（质量优先）。
支持 glm / openai / deepseek / qwen 四个 OpenAI 兼容提供商。
"""

import os
from typing import Optional

from langchain_core.language_models.chat_models import BaseChatModel

from stockflow.config import PROVIDER_DEFAULT_MODELS, PROVIDER_ENV


class LLMConfigError(RuntimeError):
    """LLM 配置缺失（通常是 API key 未设置）。"""


_PROVIDER_HINT = {
    "glm": "智谱 key 可在 https://open.bigmodel.cn 免费申请",
    "deepseek": "DeepSeek key: https://platform.deepseek.com",
    "openai": "OpenAI key: https://platform.openai.com",
    "qwen": "通义 key: https://bailian.console.aliyun.com",
    "stepfun": "阶跃星辰 key: https://platform.stepfun.com",
}


def _resolve_provider(provider: str) -> str:
    p = (provider or "glm").strip().lower()
    aliases = {"zhipu": "glm", "智谱": "glm", "dashscope": "qwen", "alibaba": "qwen",
               "step": "stepfun", "stepfun": "stepfun", "阶跃": "stepfun",
               "阶跃星辰": "stepfun", "step-5": "stepfun"}
    return aliases.get(p, p)


def create_llm(provider: str = "glm",
               tier: str = "quick",
               model: Optional[str] = None,
               config: Optional[dict] = None,
               api_key: Optional[str] = None,
               base_url: Optional[str] = None) -> BaseChatModel:
    """按提供商与档位创建 LangChain Chat 模型。

    tier: "quick"（默认 glm-4-flash）或 "deep"（默认 glm-4-plus）。
    model 显式传入时优先；其次取 config 里的 quick/deep_think_llm。

    api_key/base_url 显式传入时优先（多用户 Web 模式：每个用户自己的 key
    仅在本次请求内存中使用，不落盘、不缓存到进程全局）。
    """
    from langchain_openai import ChatOpenAI

    config = config or {}
    p = _resolve_provider(provider)
    if p not in PROVIDER_ENV:
        raise LLMConfigError(f"不支持的 LLM 提供商: {provider!r}，可选: {list(PROVIDER_ENV)}")

    env_var, default_base = PROVIDER_ENV[p]
    api_key = api_key or config.get("api_key") or os.environ.get(env_var, "")
    if not api_key:
        raise LLMConfigError(
            f"未设置环境变量 {env_var}。请在项目根目录的 .env 里写入 {env_var}=你的 API 密钥"
            f"（{_PROVIDER_HINT.get(p, '')}）")

    # base_url：显式参数 > config 覆盖（仅当不是智谱默认值）> 当前 provider 的默认端点
    cfg_base = (config.get("backend_url") or "").rstrip("/")
    glm_base = "https://open.bigmodel.cn/api/paas/v4"
    cfg_provider = (config.get("llm_provider") or "glm").strip().lower()
    if not base_url:
        # 只有「当前 provider 就是这个环境配置的目标」时才用 cfg 里的 base_url，
        # 否则 .env 里配了 stepfun 端点会把 glm 请求也带偏。
        overridden = cfg_base and cfg_base != glm_base and cfg_provider == p
        base_url = cfg_base if overridden else default_base

    # 模型：显式参数 > config 覆盖 > 当前 provider 的默认档位
    defaults = PROVIDER_DEFAULT_MODELS.get(p, ("glm-4-flash", "glm-4-plus"))
    tier_idx = 0 if tier == "quick" else 1
    if model is None:
        cfg_model = config.get("quick_think_llm" if tier == "quick" else "deep_think_llm")
        # config 里的 quick/deep 模型只对「它自己声明的 provider」生效：
        # 否则 .env 给 stepfun 配的模型名会串到 glm 请求上。
        model = cfg_model if (cfg_provider == p and cfg_model) else defaults[tier_idx]

    # 温度分层：裁决点（deep）低温度保稳定，分析/辩手（quick）较高温度保多样性
    if tier == "deep":
        temperature = config.get("temperature_deep", 0.2)
    else:
        temperature = config.get("temperature_quick", config.get("llm_temperature", 0.7))

    return ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
        max_tokens=config.get("llm_max_tokens", 4000),
        timeout=config.get("llm_timeout", 180),
    )
