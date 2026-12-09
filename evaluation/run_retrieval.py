import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from ask_prozorro.agent import CATALOG, SCHEMA, Agent, flatten

HERE = Path(__file__).parent
CACHE = HERE.parent / "data" / "retrieval_cache"
MODELS = {"e5": None, "qwen3": "databricks-qwen3-embedding-0-6b"}
QUERY_PROMPT = (
    "Below is a Ukrainian public tender. Write one short search request (4 to 9 words) that a person who has not seen "
    "this tender could type to find it. Describe the need in different words where possible. Do not copy the title, "
    "and do not use codes, dates or numbers. Write in {language}. Return only the request.\n\n{document}"
)


def cached(name, build):
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(build(), ensure_ascii=False))
    return json.loads(path.read_text())


def load_documents(agent, size):
    documents = []
    for part in range(math.ceil(size / 1000)):
        _, rows = agent.execute(
            f"SELECT tender_id, title, cpv_name, items_text, description, cpv_code FROM (SELECT *, row_number() OVER (ORDER BY md5(tender_id)) AS n "
            f"FROM {CATALOG}.{SCHEMA}.tenders_lviv WHERE length(title) > 15) WHERE n > {part * 1000} AND n <= {min(size, (part + 1) * 1000)} ORDER BY n"
        )
        documents += [dict(zip(("id", "title", "cpv", "items", "description", "code"), row)) for row in rows]
    return documents


def variants(document):
    title, cpv, items = document["title"][:300], document["cpv"] or "", (document["items"] or "")[:300]
    return {"title": title, "title_cpv": f"{title}\n{cpv}", "title_cpv_items": f"{title}\n{cpv}\n{items}"}



def embed(agent, model, texts, is_query):
    if model is None:
        encoder = agent.embedder()
        return encoder.queries(texts) if is_query else encoder.passages(texts)

    def batch(chunk):
        return [row["embedding"] for row in agent.models.invoke([model], {"input": chunk})["data"]]

    chunks = [texts[i : i + 10] for i in range(0, len(texts), 10)]
    with ThreadPoolExecutor(2) as pool:
        vectors = np.array([v for rows in pool.map(batch, chunks) for v in rows], dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def embedded(agent, label, model, texts):
    digest = hashlib.sha1("\0".join(texts).encode()).hexdigest()[:12]
    path = CACHE / f"{label}_{digest}.npy"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(path, embed(agent, model, texts, label.endswith("_query")))
    return np.load(path)


def make_queries(agent, documents):
    def one(pair):
        number, document = pair
        language = "Ukrainian" if number % 2 == 0 else "English"
        prompt = QUERY_PROMPT.format(language=language, document=variants(document)["title_cpv_items"])
        body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": 1500, "temperature": 0}
        reply = agent.models.invoke(["databricks-meta-llama-3-3-70b-instruct"], body)
        return {"id": document["id"], "language": language, "query": flatten(reply["choices"][0]["message"]["content"])}

    with ThreadPoolExecutor(3) as pool:
        return [q for q in pool.map(one, enumerate(documents)) if q["query"]]


def tokens(text):
    return [t[:6] for t in re.findall(r"[^\W\d_]{3,}", text.lower())]


def bm25(texts, queries, k1=1.2, b=0.75):
    postings, lengths = defaultdict(list), []
    for number, text in enumerate(texts):
        counts = Counter(tokens(text))
        lengths.append(sum(counts.values()))
        for token, count in counts.items():
            postings[token].append((number, count))
    average = sum(lengths) / len(lengths)
    scores = np.zeros((len(queries), len(texts)), dtype=np.float32)
    for row, query in enumerate(queries):
        for token in set(tokens(query)):
            hits = postings.get(token, [])
            idf = math.log(1 + (len(texts) - len(hits) + 0.5) / (len(hits) + 0.5))
            for number, count in hits:
                scores[row, number] += idf * count * (k1 + 1) / (count + k1 * (1 - b + b * lengths[number] / average))
    return scores


def ranks(scores):
    tiebreak = np.random.default_rng(7).random(scores.shape)
    order = np.lexsort((tiebreak, -scores), axis=1)
    result = np.empty_like(order)
    np.put_along_axis(result, order, np.arange(scores.shape[1])[None, :], axis=1)
    return result


def fuse(dense, keyword_scores):
    keyword = np.where(keyword_scores > 0, 1 / (60 + ranks(keyword_scores)), 0)
    return ranks(1 / (60 + dense) + keyword)


def metrics(rank_of_target):
    r = np.array(rank_of_target)
    return {
        "recall_at_1": round(float((r < 1).mean()), 3),
        "recall_at_10": round(float((r < 10).mean()), 3),
        "mrr_at_10": round(float(np.where(r < 10, 1 / (r + 1), 0).mean()), 3),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--documents", type=int, default=10000)
    parser.add_argument("--queries", type=int, default=200)
    parser.add_argument("--models", default="e5,qwen3")
    args = parser.parse_args()
    agent = Agent(min_interval=1.0)
    documents = cached(f"documents_{args.documents}.json", lambda: load_documents(agent, args.documents))
    queries = cached(f"queries_{args.documents}_{args.queries}.json", lambda: make_queries(agent, documents[: args.queries]))
    position = {d["id"]: i for i, d in enumerate(documents)}
    targets = np.array([position[q["id"]] for q in queries])
    texts = {name: [variants(d)[name] for d in documents] for name in ("title", "title_cpv", "title_cpv_items")}
    asked = [q["query"] for q in queries]
    groups = np.array([(d["code"] or d["id"])[:4] for d in documents])
    rows = []

    def record(name, rank_matrix):
        hit = rank_matrix[np.arange(len(targets)), targets]
        row = {"setup": name, **metrics(hit)}
        same = groups[None, :] == groups[targets][:, None]
        row["same_category_at_10"] = round(float((same & (rank_matrix < 10)).sum(axis=1).mean() / 10), 3)
        for language in ("Ukrainian", "English"):
            mask = np.array([q["language"] == language for q in queries])
            row[f"recall_at_10_{language.lower()}"] = metrics(hit[mask])["recall_at_10"]
        rows.append(row)
        print(row, flush=True)

    for variant, values in texts.items():
        keyword_scores = bm25(values, asked)
        record(f"bm25 / {variant}", ranks(keyword_scores))
        for label in args.models.split(","):
            model = MODELS[label]
            dense = ranks(embedded(agent, f"{label}_query", model, asked) @ embedded(agent, f"{label}_{variant}", model, values).T)
            record(f"{label} / {variant}", dense)
            record(f"{label} + bm25 / {variant}", fuse(dense, keyword_scores))
    report = {"documents": len(documents), "queries": len(queries), "results": rows, "query_examples": queries[:20]}
    (HERE / "results" / f"retrieval_{len(documents)}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
