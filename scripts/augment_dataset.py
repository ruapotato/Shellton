"""
Augment training dataset using paraphrasing and variations.
Massively expand the dataset from hundreds to thousands of examples.
"""
import json
import random
from pathlib import Path


# Synonym dictionaries for paraphrasing
VERB_SYNONYMS = {
    "show": ["display", "print", "get", "view", "fetch", "retrieve"],
    "list": ["show", "display", "enumerate", "get", "view"],
    "check": ["verify", "test", "examine", "inspect", "confirm"],
    "get": ["fetch", "retrieve", "obtain", "show", "display"],
    "find": ["locate", "search for", "look for", "discover"],
    "create": ["make", "generate", "build", "set up"],
    "delete": ["remove", "erase", "clear", "eliminate"],
    "read": ["view", "display", "show", "get"],
    "write": ["save", "store", "create", "put"],
    "copy": ["duplicate", "clone", "replicate"],
    "move": ["relocate", "transfer", "shift"],
    "run": ["execute", "perform", "launch", "start"],
    "set": ["configure", "define", "establish", "assign"],
}

NOUN_SYNONYMS = {
    "file": ["document", "item"],
    "directory": ["folder", "dir"],
    "command": ["instruction", "operation"],
    "output": ["result", "response"],
    "error": ["failure", "issue", "problem"],
    "log": ["record", "entry"],
}

ADJECTIVE_SYNONYMS = {
    "all": ["every", "each"],
    "current": ["present", "active"],
    "last": ["latest", "most recent", "final"],
}


def paraphrase_nl(nl_query):
    """Generate paraphrased versions of natural language query"""
    variations = [nl_query]  # Original

    # Simple word substitutions
    words = nl_query.split()

    # Try verb synonyms
    for i, word in enumerate(words):
        word_lower = word.lower().strip('.,!?')
        if word_lower in VERB_SYNONYMS:
            for synonym in VERB_SYNONYMS[word_lower][:2]:  # Take first 2 synonyms
                new_words = words.copy()
                new_words[i] = synonym
                variations.append(' '.join(new_words))

    # Add imperative variations
    if nl_query.startswith(tuple(VERB_SYNONYMS.keys())):
        # Add "please" prefix
        variations.append(f"please {nl_query}")
        # Add question form
        variations.append(f"can you {nl_query}")
        variations.append(f"could you {nl_query}")

    # Remove duplicates and return
    return list(set(variations))[:5]  # Max 5 variations per example


def add_context_variations(nl_query):
    """Add contextual variations like 'now', 'for me', etc."""
    variations = [nl_query]

    # Temporal modifiers
    if random.random() < 0.3:
        variations.append(f"{nl_query} now")
        variations.append(f"{nl_query} right now")

    # Politeness markers
    if random.random() < 0.2:
        variations.append(f"{nl_query} please")
        variations.append(f"please {nl_query}")

    # Personal markers
    if random.random() < 0.2:
        variations.append(f"{nl_query} for me")

    return variations


def augment_example(example):
    """Generate multiple variations of a single example"""
    nl_query = example['nl_query']
    sql = example['sql']

    augmented = []

    # Original
    augmented.append(example)

    # Paraphrased versions
    paraphrases = paraphrase_nl(nl_query)
    for paraphrase in paraphrases[1:]:  # Skip original
        augmented.append({
            'nl_query': paraphrase,
            'sql': sql
        })

    # Context variations
    context_vars = add_context_variations(nl_query)
    for variation in context_vars[1:]:  # Skip original
        if variation != nl_query:  # Avoid duplicates
            augmented.append({
                'nl_query': variation,
                'sql': sql
            })

    return augmented


def augment_dataset(input_file, output_file, augmentation_factor=50):
    """Augment entire dataset with massive expansion"""

    # Load original dataset
    examples = []
    with open(input_file, 'r') as f:
        for line in f:
            examples.append(json.loads(line))

    print(f"Loaded {len(examples)} original examples from {input_file}")

    # Augment with controlled randomness
    augmented = []
    for example in examples:
        # Generate all variations
        all_variations = []

        # Original
        all_variations.append(example)

        # Paraphrased versions (multiple rounds)
        nl_query = example['nl_query']
        sql = example['sql']

        # Round 1: Basic paraphrasing
        paraphrases = paraphrase_nl(nl_query)
        for para in paraphrases:
            all_variations.append({'nl_query': para, 'sql': sql})

        # Round 2: Context variations on all paraphrases
        for para in paraphrases[:3]:  # Take top 3 paraphrases
            context_vars = add_context_variations(para)
            for var in context_vars:
                if var != para:
                    all_variations.append({'nl_query': var, 'sql': sql})

        # Round 3: Mix paraphrasing + context
        for para in paraphrases[1:3]:  # Different subset
            # Add temporal modifiers
            all_variations.append({'nl_query': f"{para} now", 'sql': sql})
            all_variations.append({'nl_query': f"{para} right now", 'sql': sql})
            all_variations.append({'nl_query': f"please {para}", 'sql': sql})
            all_variations.append({'nl_query': f"could you {para}", 'sql': sql})
            all_variations.append({'nl_query': f"can you {para}", 'sql': sql})
            all_variations.append({'nl_query': f"{para} for me", 'sql': sql})

        # Deduplicate and limit
        seen = set()
        unique_variations = []
        for var in all_variations:
            key = var['nl_query'].lower().strip()
            if key not in seen:
                seen.add(key)
                unique_variations.append(var)

        # Take up to augmentation_factor variations
        augmented.extend(unique_variations[:augmentation_factor])

    # Shuffle
    random.shuffle(augmented)

    # Save
    with open(output_file, 'w') as f:
        for example in augmented:
            f.write(json.dumps(example) + '\n')

    print(f"Generated {len(augmented)} augmented examples")
    print(f"Saved to {output_file}")
    print(f"Augmentation ratio: {len(augmented) / len(examples):.1f}x")

    return len(augmented)


def main():
    """Augment both train and test sets with massive expansion"""
    import argparse

    parser = argparse.ArgumentParser(description="Augment dataset")
    parser.add_argument('--factor', type=int, default=50,
                       help='Augmentation factor (default: 50x)')
    args = parser.parse_args()

    print("=" * 80)
    print(f"Dataset Augmentation ({args.factor}x)")
    print("=" * 80)
    print()

    input_dir = "data/v2_examples"
    output_dir = f"data/v2_augmented_{args.factor}x"

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Augment training set (aggressive)
    print(f"[1] Augmenting training set ({args.factor}x)...")
    train_count = augment_dataset(
        f"{input_dir}/train.jsonl",
        f"{output_dir}/train.jsonl",
        augmentation_factor=args.factor
    )

    print()

    # Augment test set (keep moderate to avoid data leakage)
    print("[2] Augmenting test set (10x)...")
    test_count = augment_dataset(
        f"{input_dir}/test.jsonl",
        f"{output_dir}/test.jsonl",
        augmentation_factor=10  # Keep test set smaller
    )

    print()
    print("=" * 80)
    print("✅ Augmentation Complete!")
    print("=" * 80)
    print(f"\nDataset saved to {output_dir}/")
    print(f"  Train: {train_count} examples")
    print(f"  Test: {test_count} examples")
    print(f"  Total: {train_count + test_count} examples")
    print(f"\nAchieved {args.factor}x augmentation on training set")
    print("\nNext step: Train model on augmented dataset")


if __name__ == "__main__":
    random.seed(42)  # Reproducibility
    main()
