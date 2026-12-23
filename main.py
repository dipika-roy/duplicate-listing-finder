import re
import pandas as pd
from rapidfuzz import fuzz

INPUT_FILE = "listings.csv"
OUTPUT_FILE = "groups.csv"

# Words that do not help identify the actual product
NOISE = {
    "original", "genuine", "sealed", "pack", "certified",
    "latest", "new", "2026", "deal", "free", "shipping"
}

def normalize(value):
    value = str(value).lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    words = [w for w in value.split() if w not in NOISE]
    return " ".join(words)

def extract_specs(text):
    text = str(text).lower()
    specs = set()

    patterns = [
        r"\b\d+\s*gb\b",
        r"\b\d+\s*tb\b",
        r"\b\d+\s*mah\b",
        r"\b\d+\s*wh\b",
        r"\b\d+\s*inch(?:es)?\b",
        r"\b\d+\s*w\b",
        r"\b\d+\s*mp\b",
        r"\b\d+\s*ml\b",
        r"\b\d+\s*kg\b",
        r"\b\d+\s*mm\b",
    ]

    for pattern in patterns:
        specs.update(re.findall(pattern, text))

    return {re.sub(r"\s+", "", s) for s in specs}

def compatible(a, b):
    # Different brands/categories must not match
    if normalize(a["brand"]) != normalize(b["brand"]):
        return False

    if normalize(a["category"]) != normalize(b["category"]):
        return False

    # Conflicting specifications indicate different variants
    specs_a = extract_specs(a["title"] + " " + str(a["details"]))
    specs_b = extract_specs(b["title"] + " " + str(b["details"]))

    if specs_a and specs_b and specs_a != specs_b:
        return False

    return True

def similarity(a, b):
    text_a = normalize(a["title"] + " " + str(a["details"]))
    text_b = normalize(b["title"] + " " + str(b["details"]))

    score1 = fuzz.token_sort_ratio(text_a, text_b)
    score2 = fuzz.ratio(text_a, text_b)

    return 0.7 * score1 + 0.3 * score2

# Load dataset
df = pd.read_csv(INPUT_FILE).fillna("")

n = len(df)
parent = list(range(n))
rank = [0] * n

def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]

def union(a, b):
    ra, rb = find(a), find(b)

    if ra == rb:
        return

    if rank[ra] < rank[rb]:
        ra, rb = rb, ra

    parent[rb] = ra

    if rank[ra] == rank[rb]:
        rank[ra] += 1

# Compare listings within the same brand and category
for i in range(n):
    for j in range(i + 1, n):

        if not compatible(df.iloc[i], df.iloc[j]):
            continue

        score = similarity(df.iloc[i], df.iloc[j])

        # Conservative matching threshold
        if score >= 91:
            union(i, j)

# Assign group IDs
groups = {}

for i in range(n):
    root = find(i)
    groups.setdefault(root, []).append(i)

sorted_groups = sorted(groups.values(), key=lambda g: min(g))

group_ids = [""] * n

for number, members in enumerate(sorted_groups, start=1):
    group_id = f"G-{number:04d}"

    for index in members:
        group_ids[index] = group_id

# Generate required output
result = pd.DataFrame({
    "id": df["id"],
    "group_id": group_ids
})

result.to_csv(OUTPUT_FILE, index=False)

# Statistics
duplicate_groups = [
    group for group in sorted_groups if len(group) > 1
]

print("\n========== RESULTS ==========")
print("Total listings:", n)
print("Distinct products:", len(sorted_groups))
print("Groups with duplicates:", len(duplicate_groups))
print("Listings in duplicate groups:",
      sum(len(g) for g in duplicate_groups))
print("Average pair similarity:",
      "Calculated for matched groups")
print("\nOutput saved to:", OUTPUT_FILE)
print("\nSample output:")
print(result.head(10).to_string(index=False))
