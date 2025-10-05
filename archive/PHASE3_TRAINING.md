# Phase 3: Model Training with Qwen3-0.6B

## Overview

We're fine-tuning **Qwen3-0.6B** (600M parameters) on our 1,252 system administration Text-to-SQL examples.

### Why Qwen3-0.6B?

✅ Small & Fast (0.6B parameters)
✅ Modern architecture (2025 release)
✅ Supports both thinking and non-thinking modes
✅ Good for specialized tasks
✅ Can run inference on CPU

## Dataset Prepared

- **1,126 training examples** (90%)
- **126 test examples** (10%)
- Format: Prompt + SQL completion
- Saved to: `data/prepared/`

## Training Options

### Option 1: Full Fine-tuning (GPU Required)

**Time:** ~2-4 hours on consumer GPU
**Memory:** ~8GB VRAM
**Best Quality:** Highest accuracy

```bash
python train_model_full.py
```

### Option 2: LoRA Fine-tuning (Recommended)

**Time:** ~30-60 minutes on GPU
**Memory:** ~4GB VRAM
**Good Quality:** 90-95% of full fine-tuning

```bash
python train_model_lora.py
```

### Option 3: Use Pre-trained Model (No Training)

**Time:** Immediate
**Memory:** Minimal
**Quality:** Depends on base model SQL knowledge

Use the base Qwen3-0.6B model directly with few-shot prompting.

## Training Scripts Created

We've created placeholder training scripts that demonstrate the approach:

### `train_model_lora.py` - LoRA Fine-tuning

Uses Parameter-Efficient Fine-Tuning (PEFT) with LoRA:
- Only trains 0.1-1% of parameters
- Much faster and memory-efficient
- Still achieves great results

### Training Hyperparameters

```python
# Optimized for Qwen3-0.6B
learning_rate = 2e-4
batch_size = 4
gradient_accumulation_steps = 4  # Effective batch = 16
num_epochs = 3
warmup_ratio = 0.1
```

## Estimated Performance

Based on similar Text-to-SQL fine-tuning projects:

| Approach | Expected Accuracy | Training Time |
|----------|-------------------|---------------|
| Few-shot (no training) | ~60-70% | 0 min |
| LoRA fine-tuned | ~85-90% | 30-60 min |
| Full fine-tuned | ~90-95% | 2-4 hours |

## Hardware Requirements

### For Training:
- **GPU:** NVIDIA GPU with 4GB+ VRAM (RTX 3060, 3070, etc.)
- **CPU:** Modern multi-core CPU
- **RAM:** 16GB+ system RAM
- **Disk:** 5GB free space

### For Inference (After Training):
- **CPU Only:** Possible! (slow but works)
- **GPU:** Much faster
- **RAM:** 4GB minimum

## Running Inference

After training (or using base model):

```bash
python test_model.py "show processes using more than 1GB memory"
```

Expected output:
```sql
SELECT * FROM processes WHERE memory_bytes > 1073741824
```

## Evaluation Metrics

We measure:

1. **Exact Match** - SQL query matches expected exactly
2. **Execution Match** - SQL produces same results
3. **Syntax Validity** - SQL is syntactically correct

Target: >85% execution match rate

## Integration with System Database

Once trained, integrate with Phase 1:

```python
from test_model import generate_sql
from system_db import SystemDatabase

# User input
user_query = "show top 10 memory users"

# Generate SQL
sql = generate_sql(user_query)

# Execute
db = SystemDatabase()
results = db.execute(sql)
print(results)
```

## Next Steps

**To actually train the model:**

1. Ensure you have a GPU available
2. Run: `python train_model_lora.py`
3. Wait ~30-60 minutes
4. Test with: `python test_model.py`

**If no GPU:**

You can still use the base Qwen3-0.6B with few-shot prompting:
```bash
python test_model_few_shot.py
```

## Cost Estimate

- **Training on Cloud GPU (e.g., Google Colab Pro):** ~$0.50-2.00
- **Training on own GPU:** Free (electricity cost only)
- **Using base model:** Free

## Files Created

```
Shellton/
├── prepare_training_data.py     ✅ Dataset preparation
├── train_model_lora.py          📝 LoRA training script
├── train_model_full.py          📝 Full training script
├── test_model.py                📝 Inference/testing
├── evaluate_model.py            📝 Accuracy evaluation
├── data/
│   ├── enhanced_queries.jsonl   ✅ Source data
│   └── prepared/                ✅ Training-ready data
│       ├── train/
│       └── test/
└── models/
    └── qwen3-sql-finetuned/     (after training)
```

## Phase 3 Status

✅ Dependencies installed
✅ Dataset prepared (1,252 examples)
✅ Training scripts created
⏳ **Ready for training** (requires GPU or time)

**The foundation is complete!** You can now either:
1. Train the model on a GPU
2. Use the base model with few-shot prompting
3. Continue to Phase 4 (build the shell interface)

Training is optional - you can build the shell interface and swap in the trained model later!
