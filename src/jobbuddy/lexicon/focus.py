"""Focus areas: what kind of engineering a person is looking for.

A profile picks one or more focus areas. Each contributes
  * title words   that make a title count as on-target (with a role noun: "Ingénieur IA");
  * exact titles  that count on their own ("machine learning engineer");
  * content       the advert must show when the profile asks for evidence (hard terms and
                  product-context phrases, counted as distinct matches);
  * signals       weighted terms used for ranking and for the role's "shape".

To support a new kind of role, add an entry to FOCUS. Nothing else needs to change.
"""
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Focus:
    id: str
    label: str
    title_words: str                  # combined with roles.ROLE_NOUN
    titles: str                       # accepted on their own
    core_titles: str = ""             # titles that need no further content evidence
    content: str = ""                 # hard terms (distinct matches are counted)
    context: str = ""                 # product-context phrases (distinct matches are counted)
    signals: dict = field(default_factory=dict)


# The title alone states the role is AI/ML, in any word order and language.
AI_TOKEN = re.compile(
    r"\b(ai|a\.i\.|ia|ml|llms?|genai|gen ai|nlp|mlops|agentic|agents?|machine learning|"
    r"artificial intelligence|intelligence artificielle|inteligencia artificial|deep learning|"
    r"generative ai|ia g[ée]n[ée]rative)\b", re.I)

FOCUS = {
    "ai_ml": Focus(
        id="ai_ml", label="AI / ML engineering",
        title_words=r"a\.?i\.?|ml|machine learning|deep learning|llms?|rag|genai|gen ai|generative|nlp|"
                    r"agentic|agents?|artificial intelligence|intelligence artificielle|ia",
        titles=r"ai engineer|ml engineer|machine learning engineer|artificial intelligence engineer|"
               r"llm engineer|genai engineer|generative ai engineer|nlp engineer|ai software|"
               r"applied ai engineer|ai developer|ai/ml engineer|ai ml engineer|ingénieur ia",
        core_titles="@ai_token",
        content=r"\brags?\b|retrieval[- ]augmented|\bllms?\b|large language models?|generative ai|\bgen-?ai\b|"
                r"\bagentic\b|ai agents?|\blangchain\b|\blanggraph\b|llama[- ]?index|"
                r"vector (?:database|db|search|store)|\bqdrant\b|\bpinecone\b|\bweaviate\b|\bmilvus\b|"
                r"\bchroma\b|\bembeddings?\b|semantic search|\bragas\b|prompt engineering|fine[- ]tun\w+|"
                r"document (?:ai|intelligence)",
        context=r"ai[\s\-]powered|ai[\s\-]native|ai[\s\-]driven|ai[\s\-]first|"
                r"unstructured (?:data|documents?|text)|document (?:workflow|extraction|understanding)|"
                r"our (?:ai|ml) (?:platform|product|systems?)|machine learning (?:platform|product)|"
                r"natural language|knowledge (?:base|graph)|search (?:quality|relevance)|"
                r"intelligent automation|copilot|chatbot|conversational|"
                r"data extraction|information retrieval|scientific data|clinical data",
        signals={r"\brags?\b": 7, r"retrieval[- ]augmented": 7, r"\bllms?\b": 6, r"large language models?": 6,
                 r"generative ai|gen-?ai": 5, r"\bagentic\b|ai agents?": 5,
                 r"vector (?:database|db|search|store)": 6,
                 r"\bqdrant\b|\bpinecone\b|\bweaviate\b|\bmilvus\b|\bchroma\b": 6,
                 r"\blangchain\b|\blanggraph\b|llama[- ]?index": 6, r"\bembeddings?\b": 5,
                 r"semantic search": 6, r"\bnlp\b|natural language processing": 4,
                 r"\bevals?\b|evaluation": 4, r"\bragas\b": 5, r"\bprompt": 4,
                 r"document (?:ai|intelligence|processing)": 5},
    ),
    "backend": Focus(
        id="backend", label="Backend / software engineering",
        title_words=r"python|backend|back[\s\-]end|software|logiciel|informatique",
        titles=r"software engineer|software developer|backend|back[\s\-]end|python (?:engineer|developer)|"
               r"développeur|ingénieur (?:logiciel|informatique)",
        core_titles=r"software engineer|software developer|senior software|backend|back[\s\-]end|python|"
                    r"d[ée]veloppeu(?:r|se)|ing[ée]nieur (?:logiciel|d[ée]veloppement)|d[ée]veloppement|"
                    r"platform engineer|member of technical staff",
        signals={r"\bapis?\b": 4, r"\bbackend\b|back-?end": 5, r"\bfastapi\b": 6, r"\bmicroservices?\b": 4,
                 r"\bpython\b": 5, r"\bproducts?\b|\bfeatures?\b": 3,
                 r"\bpostgres\w*\b|\bmongodb\b|\bredis\b": 3, r"end[- ]to[- ]end": 3, r"\bintegrat": 3},
    ),
    "data": Focus(
        id="data", label="Data engineering",
        title_words=r"data|analytics|etl|dbt",
        titles=r"data engineer|analytics engineer|data platform engineer",
        core_titles=r"data engineer|analytics engineer",
        signals={r"\bspark\b": 4, r"\bairflow\b": 4, r"\bdbt\b": 4, r"data pipelines?": 4,
                 r"\bsnowflake\b|\bbigquery\b|\bdatabricks\b": 4, r"\bkafka\b": 3},
    ),
}

# Shape of a role, used for labelling and ranking (not for dropping).
PLATFORM_SIGNALS = {r"\bmlops\b": 6, r"\bkubernetes\b|\bk8s\b": 5, r"\bterraform\b": 5, r"\bairflow\b": 5,
                    r"\bkubeflow\b": 6, r"\bsagemaker\b": 5, r"model serving|model deployment": 5,
                    r"feature store": 5, r"\bspark\b": 4, r"data pipelines?": 4, r"\bdbt\b": 4,
                    r"infrastructure as code": 4}
RESEARCH_SIGNALS = {r"\bphd\b": 4, r"publications?": 3, r"pre-?training|post-?training": 5,
                    r"research scientist": 5, r"computer vision": 4, r"reinforcement learning": 4,
                    r"\bcuda\b": 4, r"distributed training": 4, r"diffusion models?": 4}
TITLE_GOOD = re.compile(r"\b(ai engineer|ai software|software engineer|backend|back-end|full[- ]?stack|"
                        r"llm engineer|genai engineer|ai application|applied ai|product engineer)\b", re.I)
TITLE_PLATFORM = re.compile(r"\b(mlops|ml platform|ml infrastructure|machine learning platform|"
                            r"data engineer|devops|sre|site reliability)\b", re.I)


def compile_focus(ids):
    """Combined patterns for the chosen focus areas."""
    chosen = [FOCUS[i] for i in ids if i in FOCUS]
    def alt(parts):
        parts = [p for p in parts if p]
        return re.compile(r"\b(?:" + "|".join(f"(?:{p})" for p in parts) + r")\b", re.I) if parts else None
    core = [f.core_titles for f in chosen if f.core_titles and f.core_titles != "@ai_token"]
    return {
        "title_words": alt(f.title_words for f in chosen),
        "titles": alt(f.titles for f in chosen),
        "core_titles": alt(core),
        "ai_token_core": any(f.core_titles == "@ai_token" for f in chosen),
        "content": alt(f.content for f in chosen if f.content),
        "context": alt(f.context for f in chosen if f.context),
        "signals": {k: v for f in chosen for k, v in f.signals.items()},
    }
