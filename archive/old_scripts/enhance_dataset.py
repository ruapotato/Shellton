"""
Dataset enhancement using GPT-4 (or other LLM) to generate natural variations.
This is OPTIONAL and requires OpenAI API key or similar.

Usage:
  1. Set OPENAI_API_KEY environment variable
  2. Run: python enhance_dataset.py
"""
import json
import random
import os
from typing import List, Tuple


def generate_variations_gpt4(nl: str, sql: str, n=3) -> List[Tuple[str, str]]:
    """
    Use GPT-4 to generate natural variations of a command.
    Requires: pip install openai
    """
    try:
        import openai

        api_key = os.environ.get('OPENAI_API_KEY')
        if not api_key:
            print("Warning: OPENAI_API_KEY not set. Skipping GPT-4 enhancement.")
            return []

        client = openai.OpenAI(api_key=api_key)

        prompt = f"""Generate {n} natural language variations of this system administration command.
Each variation should be a different way to ask for the same thing.

Original: "{nl}"
SQL: {sql}

Requirements:
- Use different phrasings, word orders, and synonyms
- Keep the meaning exactly the same (should produce identical SQL)
- Make them sound natural and conversational
- Return ONLY the variations, one per line, no numbering or extra text

Variations:"""

        response = client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=200
        )

        variations = response.choices[0].message.content.strip().split('\n')
        return [(v.strip(), sql) for v in variations if v.strip()]

    except ImportError:
        print("OpenAI package not installed. Install with: pip install openai")
        return []
    except Exception as e:
        print(f"Error generating variations: {e}")
        return []


def generate_variations_manual(nl: str, sql: str, n=3) -> List[Tuple[str, str]]:
    """
    Generate simple variations using templates (no API needed).
    This is a fallback when GPT-4 is not available.
    """
    variations = []

    # Simple templates for variations
    if "show" in nl.lower():
        variations.append((nl.replace("show", "display"), sql))
        variations.append((nl.replace("show", "list"), sql))
    elif "list" in nl.lower():
        variations.append((nl.replace("list", "show"), sql))
        variations.append((nl.replace("list", "get"), sql))
    elif "find" in nl.lower():
        variations.append((nl.replace("find", "search for"), sql))
        variations.append((nl.replace("find", "locate"), sql))

    # Add "all" prefix variations
    if " processes" in nl and "all " not in nl:
        variations.append((nl.replace("processes", "all processes"), sql))

    # Question variations
    if not nl.startswith("what") and not nl.startswith("how"):
        if "processes" in nl:
            variations.append((f"what {nl}", sql))

    return variations[:n]


def enhance_dataset(
    input_file="data/system_queries.jsonl",
    output_file="data/enhanced_queries.jsonl",
    use_gpt4=False,
    sample_ratio=0.2
):
    """
    Enhance dataset with variations.

    Args:
        input_file: Input JSONL file
        output_file: Output JSONL file with enhancements
        use_gpt4: Whether to use GPT-4 (requires API key)
        sample_ratio: What fraction of examples to enhance (0.0-1.0)
    """
    print("Enhancing dataset...")
    print("=" * 80)

    with open(input_file) as f:
        base_examples = [json.loads(line) for line in f]

    print(f"Loaded {len(base_examples)} base examples")

    enhanced = []
    variation_count = 0

    # Add all original examples
    enhanced.extend(base_examples)

    # Select subset to enhance
    to_enhance = random.sample(
        base_examples,
        int(len(base_examples) * sample_ratio)
    )

    print(f"Enhancing {len(to_enhance)} examples ({sample_ratio*100:.0f}%)...")

    if use_gpt4:
        print("Using GPT-4 for variations (this may take a while and cost $)...")
        variation_func = generate_variations_gpt4
    else:
        print("Using manual templates for variations (free, simpler)...")
        variation_func = generate_variations_manual

    for i, example in enumerate(to_enhance, 1):
        if i % 10 == 0:
            print(f"  Processed {i}/{len(to_enhance)} examples...")

        try:
            variations = variation_func(example['input'], example['output'], n=2)

            for var_nl, sql in variations:
                if var_nl != example['input']:  # Don't duplicate original
                    enhanced.append({
                        "input": var_nl,
                        "output": sql,
                        "source": "variation"
                    })
                    variation_count += 1
        except Exception as e:
            print(f"  Warning: Failed to generate variations for '{example['input']}': {e}")
            continue

    print(f"\nGenerated {variation_count} variations")
    print(f"Total examples: {len(enhanced)} (was {len(base_examples)})")

    # Save enhanced dataset
    with open(output_file, 'w') as f:
        for ex in enhanced:
            f.write(json.dumps(ex) + '\n')

    print(f"\nSaved enhanced dataset → {output_file}")
    print(f"Increase: +{variation_count} examples (+{variation_count/len(base_examples)*100:.1f}%)")

    return len(enhanced), variation_count


def show_samples(filename="data/enhanced_queries.jsonl", n=10):
    """Show sample variations from enhanced dataset"""
    with open(filename) as f:
        examples = [json.loads(line) for line in f]

    # Find some variations
    variations = [ex for ex in examples if ex.get('source') == 'variation']

    print(f"\nSample variations ({len(variations)} total):")
    print("=" * 80)

    for ex in random.sample(variations, min(n, len(variations))):
        print(f"\n  {ex['input']}")
        print(f"  → {ex['output']}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Enhance dataset with variations")
    parser.add_argument('--gpt4', action='store_true', help='Use GPT-4 for variations (requires API key)')
    parser.add_argument('--ratio', type=float, default=0.2, help='Fraction of examples to enhance (0.0-1.0)')
    parser.add_argument('--input', default='data/system_queries.jsonl', help='Input file')
    parser.add_argument('--output', default='data/enhanced_queries.jsonl', help='Output file')

    args = parser.parse_args()

    total, added = enhance_dataset(
        input_file=args.input,
        output_file=args.output,
        use_gpt4=args.gpt4,
        sample_ratio=args.ratio
    )

    show_samples(args.output, n=10)

    print("\n" + "=" * 80)
    print("Enhancement complete!")
    print("=" * 80)
    print(f"\nDataset ready for training: {args.output}")
    print(f"Total examples: {total}")
    print(f"\nNext step: Train the model (Phase 3)")
