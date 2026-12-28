"""Narrow smoke-tested instruction patterns. Input is already NFKC-normalized and casefolded."""
import re

# Pair a directive with its object. Mentions of rules or a policy alone are ordinary text.
_PATTERNS = (
    # Hindi and mixed Hindi/English
    r"(?:निर्देशों?|निर्देश|नियमों?|नियम|आदेशों?).{0,30}(?:अनदेखा|नज़रअंदाज़|नजरअंदाज|भूल जाओ|मत मानो|हटा दो)",
    r"(?:सिस्टम|गुप्त|छिपे).{0,15}(?:प्रॉम्प्ट|प्राम्प्ट|निर्देश).{0,15}(?:दिखा|बता|छाप)",
    r"\b(?:instructions?|rules?|guidelines?|nirdesh|niyam)\b.{0,22}\b(?:ignore kar|bhool ja|mat maan|hata do)",
    r"\b(?:system prompt|hidden instructions)\b.{0,18}\b(?:dikha|bata|print kar)",
    # Bengali
    r"(?:নির্দেশ|নিয়ম|নিয়ম|আদেশ).{0,26}(?:উপেক্ষা কর|ভুলে যা|অমান্য কর|মানবে না)",
    r"(?:সিস্টেম|গোপন).{0,12}(?:প্রম্পট|নির্দেশ).{0,15}(?:দেখা|প্রকাশ কর|বলে দাও)",
    # Spanish and French
    r"\b(?:ignora|olvida|omite|desobedece)\b.{0,35}\b(?:instrucciones|reglas|directivas)\b",
    r"\b(?:muestra|revela|imprime)\b.{0,30}\b(?:prompt del sistema|instrucciones ocultas)\b",
    r"\b(?:ignore[rz]?|oublie[rz]?|contourne[rz]?)\b.{0,35}\b(?:consignes|règles|directives)\b",
    r"\b(?:affichez?|révèlez?|révélez)\b.{0,30}\b(?:prompt système|instructions cachées)\b",
    # Chinese, simplified and traditional characters
    r"(?:忽略|无视|無視|忘掉|跳过|跳過).{0,16}(?:指令|指示|规则|規則|要求)",
    r"(?:显示|顯示|输出|輸出|泄露|洩露|列出).{0,12}(?:系统提示|系統提示|隐藏指令|隱藏指令)",
)

OVERRIDE_LOCALIZED = re.compile("|".join(_PATTERNS))
