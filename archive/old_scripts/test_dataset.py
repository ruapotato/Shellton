"""
Test generated synthetic queries against the actual SystemDatabase.
Validates that all generated SQL is syntactically correct.
"""
import json
import random
from system_db import SystemDatabase


def test_dataset(dataset_file="data/system_queries.jsonl", sample_size=50):
    """Test a sample of queries from the dataset"""
    print("Testing synthetic dataset against SystemDatabase...")
    print("=" * 80)

    # Load dataset
    with open(dataset_file) as f:
        dataset = [json.loads(line) for line in f]

    print(f"Loaded {len(dataset)} examples from {dataset_file}")

    # Test a random sample
    sample = random.sample(dataset, min(sample_size, len(dataset)))

    print(f"Testing {len(sample)} random queries...\n")

    db = SystemDatabase()

    success_count = 0
    error_count = 0
    errors = []

    for i, example in enumerate(sample, 1):
        nl = example['input']
        sql = example['output']

        try:
            # Execute the query
            result = db.execute(sql)

            # Check if it's an error
            if isinstance(result, dict) and 'error' in result:
                error_count += 1
                errors.append({
                    'nl': nl,
                    'sql': sql,
                    'error': result['error']
                })
                print(f"❌ {i}. FAILED")
                print(f"   NL: {nl}")
                print(f"   SQL: {sql}")
                print(f"   Error: {result['error']}\n")
            else:
                success_count += 1
                # Show successful query
                result_count = len(result) if isinstance(result, list) else "OK"
                print(f"✓ {i}. {nl}")
                print(f"   SQL: {sql}")
                print(f"   Result: {result_count} rows\n")

        except Exception as e:
            error_count += 1
            errors.append({
                'nl': nl,
                'sql': sql,
                'error': str(e)
            })
            print(f"❌ {i}. EXCEPTION")
            print(f"   NL: {nl}")
            print(f"   SQL: {sql}")
            print(f"   Exception: {str(e)}\n")

    # Summary
    print("=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Total tested: {len(sample)}")
    print(f"Successful: {success_count} ({success_count/len(sample)*100:.1f}%)")
    print(f"Failed: {error_count} ({error_count/len(sample)*100:.1f}%)")

    if errors:
        print(f"\n⚠️  {len(errors)} queries had errors:")
        for err in errors[:5]:  # Show first 5 errors
            print(f"\n  NL: {err['nl']}")
            print(f"  SQL: {err['sql']}")
            print(f"  Error: {err['error']}")

        if len(errors) > 5:
            print(f"\n  ... and {len(errors) - 5} more errors")
    else:
        print("\n✅ All tested queries executed successfully!")

    return success_count, error_count


def validate_all_queries(dataset_file="data/system_queries.jsonl"):
    """Quick validation of all queries (just syntax check)"""
    print("\nQuick validation of ALL queries...")
    print("=" * 80)

    with open(dataset_file) as f:
        dataset = [json.loads(line) for line in f]

    db = SystemDatabase()

    valid = 0
    invalid = 0

    for example in dataset:
        sql = example['output']

        try:
            # Just try to prepare the query (won't execute for all)
            # This is a quick syntax check
            result = db.execute(sql)
            if not (isinstance(result, dict) and 'error' in result):
                valid += 1
            else:
                invalid += 1
        except:
            invalid += 1

    print(f"Total queries: {len(dataset)}")
    print(f"Valid: {valid} ({valid/len(dataset)*100:.1f}%)")
    print(f"Invalid: {invalid} ({invalid/len(dataset)*100:.1f}%)")


if __name__ == "__main__":
    # Test a sample
    success, errors = test_dataset(sample_size=30)

    # Quick check all
    # validate_all_queries()
