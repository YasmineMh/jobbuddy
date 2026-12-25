"""Skill taxonomy and extraction.

Deterministic on purpose: the same posting always yields the same skills, so month-over-month
trends compare like with like. Each skill has one canonical id, a category, and a regex of
aliases. The skills a person has are listed in their profile; everything else the market asks
for is a candidate learning gap.

Required vs nice-to-have is a heuristic: a mention that falls after a "nice to have / bonus /
preferred / a plus" heading (and before the next benefits-style heading), or in a sentence that
itself says "a plus", counts as nice-to-have. It is labelled as such in the UI.
"""
import re

# (id, label, category, alias regex)
TAXONOMY = [
    # Languages
    ("python", "Python", "Languages", r"\bpython\b"),
    ("typescript", "TypeScript", "Languages", r"\btypescript\b"),
    ("javascript", "JavaScript", "Languages", r"\bjavascript\b|\bnode\.?js\b"),
    ("go", "Go", "Languages", r"\bgolang\b|\bgo\b(?= (?:or|and|/|,)|,| developer| engineer)"),
    ("rust", "Rust", "Languages", r"\brust\b"),
    ("java", "Java", "Languages", r"\bjava\b(?!script)"),
    ("scala", "Scala", "Languages", r"\bscala\b"),
    ("cpp", "C++", "Languages", r"c\+\+"),
    ("sql", "SQL", "Languages", r"\bsql\b"),
    # LLM & GenAI
    ("llm", "LLMs", "LLM & GenAI", r"\bllms?\b|large language models?"),
    ("genai", "Generative AI", "LLM & GenAI", r"generative ai|\bgen ?ai\b|ia g[ée]n[ée]rative"),
    ("prompt_engineering", "Prompt engineering", "LLM & GenAI", r"prompt(?:ing| engineering| design)"),
    ("fine_tuning", "Fine-tuning", "LLM & GenAI", r"fine[- ]?tun(?:e|ing)|\blora\b|\bqlora\b|\bpeft\b|\bsft\b"),
    ("rlhf", "RLHF / preference tuning", "LLM & GenAI", r"\brlhf\b|\bdpo\b|preference (?:tuning|optimi[sz]ation)|reinforcement learning from human"),
    ("llm_serving", "LLM serving (vLLM/TGI)", "LLM & GenAI", r"\bvllm\b|\btgi\b|text generation inference|\btriton\b|\bsglang\b|tensorrt"),
    ("quantization", "Quantization / compression", "LLM & GenAI", r"quanti[sz]ation|model compression|distillation|pruning|\bgguf\b|\bgptq\b|\bawq\b"),
    ("local_llms", "Open-weight LLMs", "LLM & GenAI", r"\bllama\b|\bmistral\b|\bmixtral\b|\bqwen\b|open[- ](?:source|weight) (?:llms?|models)|\bollama\b|llama\.?cpp"),
    ("openai_api", "OpenAI / Anthropic APIs", "LLM & GenAI", r"openai|\bgpt-?\d|anthropic|\bclaude\b|azure openai"),
    ("multimodal", "Multimodal / vision-language", "LLM & GenAI", r"multimodal|multi-modal|vision[- ]language|\bvlms?\b"),
    ("structured_output", "Structured output / function calling", "LLM & GenAI", r"function calling|tool calling|tool use|structured outputs?|json mode"),
    # Retrieval & search
    ("rag", "RAG", "Retrieval & Search", r"\brag\b|retrieval[- ]augmented"),
    ("embeddings", "Embeddings", "Retrieval & Search", r"embeddings?\b"),
    ("vector_search", "Vector search", "Retrieval & Search", r"vector (?:search|database|db|store)s?|semantic search|similarity search|\bann\b"),
    ("hybrid_search", "Hybrid search / BM25", "Retrieval & Search", r"hybrid search|\bbm25\b|lexical search|sparse retrieval"),
    ("reranking", "Re-ranking", "Retrieval & Search", r"re-?rank(?:ing|er)s?|cross-encoder"),
    ("knowledge_graph", "Knowledge graphs", "Retrieval & Search", r"knowledge graphs?|graph ?rag|\bneo4j\b"),
    ("search_engines", "Search engines (ES/OpenSearch/Solr)", "Retrieval & Search", r"elasticsearch|elastic search|opensearch|\bsolr\b|\bvespa\b"),
    ("qdrant", "Qdrant", "Vector DBs", r"\bqdrant\b"),
    ("pinecone", "Pinecone", "Vector DBs", r"\bpinecone\b"),
    ("weaviate", "Weaviate", "Vector DBs", r"\bweaviate\b"),
    ("milvus", "Milvus", "Vector DBs", r"\bmilvus\b"),
    ("chroma", "Chroma", "Vector DBs", r"\bchroma(?:db)?\b"),
    ("pgvector", "pgvector", "Vector DBs", r"\bpgvector\b"),
    # Agents & orchestration
    ("agents", "AI agents", "Agents", r"\bagentic\b|ai agents?|llm agents?|multi-agent|autonomous agents?"),
    ("langchain", "LangChain", "Agents", r"\blangchain\b"),
    ("langgraph", "LangGraph", "Agents", r"\blanggraph\b"),
    ("llamaindex", "LlamaIndex", "Agents", r"llama ?index"),
    ("crewai", "CrewAI / AutoGen", "Agents", r"\bcrewai\b|\bautogen\b|semantic kernel"),
    ("mcp", "Model Context Protocol", "Agents", r"model context protocol|\bmcp\b"),
    ("dspy", "DSPy", "Agents", r"\bdspy\b"),
    ("haystack", "Haystack", "Agents", r"\bhaystack\b"),
    # Evaluation & safety
    ("llm_eval", "LLM evaluation", "Evaluation & Safety", r"\bevals?\b|evaluation (?:framework|harness|pipeline)s?|llm[- ]as[- ]a[- ]judge|\bragas\b|benchmark(?:ing)?"),
    ("observability_llm", "LLM observability", "Evaluation & Safety", r"langfuse|langsmith|arize|phoenix|weights & biases|\bw&b\b|wandb|helicone"),
    ("guardrails", "Guardrails / AI safety", "Evaluation & Safety", r"guardrails?|red[- ]team|responsible ai|ai safety|hallucination"),
    ("ab_testing", "A/B testing", "Evaluation & Safety", r"a/b test|experimentation platform|online experiment"),
    # ML frameworks / classic ML
    ("pytorch", "PyTorch", "ML Frameworks", r"pytorch|\btorch\b"),
    ("tensorflow", "TensorFlow / Keras", "ML Frameworks", r"tensorflow|\bkeras\b"),
    ("jax", "JAX", "ML Frameworks", r"\bjax\b"),
    ("huggingface", "Hugging Face / Transformers", "ML Frameworks", r"hugging ?face|\btransformers\b"),
    ("sklearn", "scikit-learn", "ML Frameworks", r"scikit-?learn|sklearn"),
    ("xgboost", "Gradient boosting", "ML Frameworks", r"xgboost|lightgbm|catboost|gradient boost"),
    ("spacy", "spaCy", "ML Frameworks", r"\bspacy\b"),
    ("deep_learning", "Deep learning", "ML Frameworks", r"deep learning|neural networks?"),
    ("nlp", "NLP", "ML Frameworks", r"\bnlp\b|natural language processing|\bnlu\b|\bner\b|named entity"),
    ("computer_vision", "Computer vision", "ML Frameworks", r"computer vision|\bocr\b|image (?:recognition|classification|segmentation)|object detection"),
    ("speech", "Speech (ASR/TTS)", "ML Frameworks", r"\basr\b|speech recognition|speech-to-text|text-to-speech|\btts\b|voice ai"),
    ("recsys", "Recommender systems", "ML Frameworks", r"recommend(?:er|ation) systems?|recsys|personali[sz]ation"),
    ("time_series", "Time series / forecasting", "ML Frameworks", r"time[- ]series|forecasting"),
    ("statistics", "Statistics", "ML Frameworks", r"statistic(?:s|al)|bayesian|causal inference"),
    ("distributed_training", "Distributed training / GPUs", "ML Frameworks", r"distributed training|\bcuda\b|\bgpus?\b|\bdeepspeed\b|\bfsdp\b|multi-node"),
    # MLOps & platform
    ("mlops", "MLOps", "MLOps & Platform", r"\bmlops\b|\bllmops\b|ml ops|model deployment|model serving"),
    ("docker", "Docker", "MLOps & Platform", r"\bdocker\b|container(?:s|i[sz]ation)\b"),
    ("kubernetes", "Kubernetes", "MLOps & Platform", r"kubernetes|\bk8s\b|\bhelm\b|\beks\b|\bgke\b|\baks\b"),
    ("terraform", "Terraform / IaC", "MLOps & Platform", r"terraform|infrastructure as code|\biac\b|pulumi|cloudformation"),
    ("cicd", "CI/CD", "MLOps & Platform", r"\bci/cd\b|\bci\b|continuous (?:integration|delivery|deployment)|github actions|gitlab ci|jenkins"),
    ("mlflow", "MLflow / experiment tracking", "MLOps & Platform", r"mlflow|experiment tracking|kubeflow|sagemaker pipelines|vertex pipelines"),
    ("airflow", "Workflow orchestration", "MLOps & Platform", r"airflow|dagster|prefect|\bkedro\b|argo workflows|temporal\b"),
    ("monitoring", "Monitoring & observability", "MLOps & Platform", r"observability|monitoring|prometheus|grafana|datadog|sentry|opentelemetry"),
    ("linux", "Linux", "MLOps & Platform", r"\blinux\b|\bbash\b|shell scripting"),
    # Cloud
    ("aws", "AWS", "Cloud", r"\baws\b|amazon web services|sagemaker|bedrock|\blambda\b|\bs3\b|\bec2\b"),
    ("gcp", "GCP", "Cloud", r"\bgcp\b|google cloud|vertex ai|bigquery"),
    ("azure", "Azure", "Cloud", r"\bazure\b"),
    # Data
    ("postgres", "PostgreSQL", "Data", r"postgres(?:ql)?"),
    ("mongodb", "MongoDB", "Data", r"mongo ?db"),
    ("redis", "Redis", "Data", r"\bredis\b"),
    ("kafka", "Kafka / streaming", "Data", r"\bkafka\b|event streaming|kinesis|pub/?sub|rabbitmq"),
    ("spark", "Spark / big data", "Data", r"\bspark\b|pyspark|databricks|\bhadoop\b"),
    ("data_pipelines", "Data pipelines / ETL", "Data", r"data pipelines?|\betl\b|\belt\b|\bdbt\b|data engineering"),
    ("snowflake", "Data warehouses", "Data", r"snowflake|redshift|data warehouse|clickhouse"),
    ("pandas", "pandas / NumPy", "Data", r"\bpandas\b|\bnumpy\b|\bpolars\b"),
    ("web_scraping", "Web scraping", "Data", r"scrapy|web scraping|crawl(?:er|ing)"),
    # Backend
    ("fastapi", "FastAPI", "Backend & APIs", r"fastapi"),
    ("django", "Django", "Backend & APIs", r"\bdjango\b"),
    ("flask", "Flask", "Backend & APIs", r"\bflask\b"),
    ("rest_api", "REST API design", "Backend & APIs", r"\brest(?:ful)?\b|\bapis?\b"),
    ("grpc", "gRPC / GraphQL", "Backend & APIs", r"\bgrpc\b|graphql"),
    ("async", "Async / concurrency", "Backend & APIs", r"asyncio|\basync\b|concurrency"),
    ("microservices", "Microservices / distributed systems", "Backend & APIs", r"microservices?|distributed systems?|event[- ]driven"),
    ("system_design", "System design / scalability", "Backend & APIs", r"system design|scalab(?:le|ility)|high[- ]availability|low[- ]latency"),
    ("testing", "Testing (pytest/TDD)", "Backend & APIs", r"pytest|unit tests?|\btdd\b|test-driven|integration tests?"),
    ("security", "Security / privacy (GDPR)", "Backend & APIs", r"\bgdpr\b|data privacy|security best practices|soc ?2|iso ?27001"),
    ("frontend", "Frontend (React)", "Backend & APIs", r"\breact\b|next\.?js|\bvue\b|frontend|front-end"),
    # Ways of working
    ("product_mindset", "Product mindset / ownership", "Ways of Working", r"product[- ]minded|product mindset|end[- ]to[- ]end ownership|ownership"),
    ("mentoring", "Mentoring", "Ways of Working", r"mentor(?:ing|ship)?"),
    ("agile", "Agile / Scrum", "Ways of Working", r"\bagile\b|\bscrum\b|kanban"),
    ("startup", "Startup experience", "Ways of Working", r"start-?up experience|fast-paced|early[- ]stage"),
    ("research_papers", "Research / publications", "Ways of Working", r"publications?|\bneurips\b|\bicml\b|\bacl\b|research papers?|state[- ]of[- ]the[- ]art"),
    # Domains
    ("legal", "Legal / compliance domain", "Domains", r"legal ?tech|legal (?:ai|domain|industry|professionals|teams|documents|research|workflows)|law firms?|lawyers?|regtech|contract (?:review|analysis|intelligence|management)|regulatory compliance"),
    ("finance", "Finance / fintech domain", "Domains", r"fintech|banking|payments? (?:platform|infrastructure|processing)|financial services|insurtech|insurance (?:industry|sector|products|claims)"),
    ("healthcare", "Healthcare / life sciences domain", "Domains", r"healthcare|clinical|medical (?:imaging|records|devices|data)|pharma(?:ceutical)?\b|biotech|life sciences|patients?\b"),
    ("document_ai", "Document intelligence", "Domains", r"document (?:intelligence|understanding|processing|ai|parsing|extraction)|\bidp\b|pdf parsing"),
    ("conversational", "Conversational AI", "Domains", r"chatbots?|conversational ai|voicebots?|virtual assistants?|dialog(?:ue)? systems?"),
    ("quantum", "Quantum computing", "Domains", r"quantum"),
]

# Not technical skills: shown, but never counted as a gap or towards the match ratio.
SOFT_CATEGORIES = ("Ways of Working", "Domains")

LABEL = {sid: label for sid, label, _, _ in TAXONOMY}
CATEGORY = {sid: cat for sid, _, cat, _ in TAXONOMY}
_COMPILED = [(sid, re.compile(rx, re.I)) for sid, _, _, rx in TAXONOMY]

NICE_HEADER = re.compile(
    r"nice[- ]to[- ]haves?|bonus(?: points)?|preferred (?:qualifications|skills|experience)|"
    r"would be a plus|is a plus|are a plus|good to have|desirable|"
    r"atouts?|un plus|serait un plus|appr[ée]ci[ée]", re.I)
END_HEADER = re.compile(
    r"what we offer|benefits|perks|why join|about us|our offer|ce que nous offrons|avantages|"
    r"how to apply|hiring process|interview process|compensation", re.I)
SENT_PLUS = re.compile(r"\b(?:a plus|is a plus|bonus|nice to have|preferred|un plus|appr[ée]ci[ée])\b", re.I)


def _nice_spans(text):
    spans = []
    for m in NICE_HEADER.finditer(text):
        end_m = END_HEADER.search(text, m.end())
        end = end_m.start() if end_m else min(len(text), m.end() + 1500)
        spans.append((m.start(), end))
    return spans


def extract(text):
    """Return {skill_id: required(bool)} for a description."""
    if not text:
        return {}
    spans = _nice_spans(text)
    found = {}
    for sid, rx in _COMPILED:
        required = None
        for m in rx.finditer(text):
            pos = m.start()
            in_nice = any(a <= pos < b for a, b in spans)
            s0 = max(text.rfind(".", 0, pos), text.rfind("\n", 0, pos)) + 1
            s1 = text.find(".", pos)
            sentence = text[s0:s1 if s1 != -1 else pos + 200]
            is_required = not (in_nice or SENT_PLUS.search(sentence))
            required = is_required if required is None else (required or is_required)
            if required:
                break
        if required is not None:
            found[sid] = required
    return found


def match_ratio(found, have):
    """Share of a posting's REQUIRED skills the person has (None when it names none)."""
    req = [s for s, r in found.items() if r and CATEGORY.get(s) not in SOFT_CATEGORIES]
    if not req:
        return None
    return round(sum(1 for s in req if s in have) / len(req), 3)
