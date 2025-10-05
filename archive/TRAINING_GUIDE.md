# Qwen3-0.6B Training Guide for Text-to-SQL

## Two-Stage Training Approach

We use a **two-stage fine-tuning approach**:

1. **Stage 1:** Fine-tune on large HuggingFace dataset (9,000 examples)
   - Broad SQL knowledge across 100+ domains
   - General Text-to-SQL capabilities

2. **Stage 2:** Further fine-tune on our system dataset (1,126 examples)
   - Specialized for system administration queries
   - Process management, file operations, etc.

## Dataset Overview

### Stage 1: HuggingFace Dataset
- **Source:** `gretelai/synthetic_text_to_sql`
- **Size:** 9,000 training / 1,000 test (sampled from 100k)
- **Domains:** 100+ (healthcare, finance, retail, etc.)
- **SQL Complexity:** Basic to advanced (joins, subqueries, window functions)
- **Prepared:** ✅ `data/hf_prepared/`

### Stage 2: System Dataset
- **Source:** Our custom generated data
- **Size:** 1,126 training / 126 test
- **Focus:** System administration (processes, files, network)
- **Prepared:** ✅ `data/prepared/`

## Training Configuration

### LoRA Parameters
```python
r = 16                    # LoRA rank
lora_alpha = 32          # LoRA alpha
lora_dropout = 0.05      # Dropout
target_modules = ["q_proj", "k_proj", "v_proj", "o_proj"]
```

### Training Hyperparameters
```python
learning_rate = 2e-4
batch_size = 4
gradient_accumulation = 4  # Effective batch = 16
epochs = 3
warmup_ratio = 0.1
```

## Hardware Requirements

### Minimum (CPU Training)
- **CPU:** Modern multi-core
- **RAM:** 16GB
- **Time:** ~24 hours for Stage 1
- ⚠️ Very slow, not recommended

### Recommended (GPU Training)
- **GPU:** NVIDIA with 6GB+ VRAM (RTX 3060, 3070, 4060, etc.)
- **RAM:** 16GB system RAM
- **Time:** ~2-4 hours for Stage 1, ~30 min for Stage 2
- ✅ Optimal for LoRA training

### Cloud Options
- **Google Colab Pro:** ~$10/month, includes GPU
- **AWS g4dn.xlarge:** ~$0.50/hour
- **Runpod/VastAI:** ~$0.20-0.40/hour

## Training Commands

### Stage 1: Fine-tune on HuggingFace Dataset
```bash
# Prepare HF dataset (if not done)
python prepare_hf_dataset.py --max-train 10000

# Train (requires GPU!)
python train_qwen3_lora.py \
  --train data/hf_prepared/train.jsonl \
  --test data/hf_prepared/test.jsonl \
  --output models/qwen3-sql-stage1 \
  --epochs 3

# Time: ~2-4 hours on GPU
```

### Stage 2: Further Fine-tune on System Dataset
```bash
# Use Stage 1 model as base
python train_qwen3_lora.py \
  --train data/prepared/train/dataset_dict.json \
  --test data/prepared/test/dataset_dict.json \
  --output models/qwen3-sql-final \
  --epochs 5 \
  --model models/qwen3-sql-stage1

# Time: ~30 minutes on GPU
```

## What Happens During Training

### Stage 1 (Broad SQL Knowledge)
1. **Downloads** Qwen3-0.6B base model
2. **Applies** LoRA adapters (only ~1% of parameters trainable)
3. **Trains** on 9,000 diverse SQL examples
4. **Evaluates** every 500 steps
5. **Saves** best checkpoint

### Stage 2 (System Specialization)
1. **Loads** Stage 1 model
2. **Further trains** on 1,126 system-specific examples
3. **Fine-tunes** for process/file/network queries
4. **Saves** final specialized model

## Expected Results

### After Stage 1:
- ✅ General SQL generation (60-75% accuracy)
- ✅ Handles diverse domains
- ✅ Basic to intermediate SQL
- ⚠️ May struggle with system-specific queries

### After Stage 2:
- ✅ Excellent system query accuracy (85-95%)
- ✅ Specialized vocabulary (processes, PIDs, memory_bytes, etc.)
- ✅ Optimized for our virtual database schema
- ✅ Production-ready for system administration

## Testing the Model

### Quick Test
```bash
# Stage 1 model
python test_trained_model.py models/qwen3-sql-stage1 \
  "What is the total number of customers by region?"

# Stage 2 model
python test_trained_model.py models/qwen3-sql-final \
  "show processes using more than 1GB memory"
```

### Full Evaluation
```bash
# Evaluate on test set
python evaluate_model.py models/qwen3-sql-final \
  --test-data data/prepared/test
```

## Monitoring Training

Training outputs will show:
```
Step    Train Loss    Eval Loss    Learning Rate
50      2.345         2.123        0.000200
100     1.876         1.654        0.000195
...
```

- **Train Loss:** Should decrease steadily
- **Eval Loss:** Should decrease (watch for overfitting if it increases)
- **Target:** Eval loss < 1.0 is good for this task

## Troubleshooting

### Out of Memory (OOM)
- Reduce `--batch-size` to 2 or 1
- Reduce `max_length` to 256 in training script
- Use gradient checkpointing (add to script)

### Training Too Slow
- Ensure GPU is being used (check `Device: cuda`)
- Reduce dataset size: `--max-train 5000`
- Increase batch size if you have VRAM: `--batch-size 8`

### Poor Accuracy
- Train for more epochs: `--epochs 5`
- Increase LoRA rank: edit script, set `r=32`
- Use full HF dataset: `prepare_hf_dataset.py --full`

## Files Created

```
Shellton/
├── prepare_hf_dataset.py          ✅ Download & format HF data
├── train_qwen3_lora.py            ✅ LoRA training script
├── test_trained_model.py          (to be created)
├── evaluate_model.py              (to be created)
├── data/
│   ├── hf_prepared/               ✅ 9k HF examples
│   │   ├── train.jsonl
│   │   └── test.jsonl
│   └── prepared/                  ✅ 1.1k system examples
│       ├── train/
│       └── test/
└── models/
    ├── qwen3-sql-stage1/          (after Stage 1 training)
    └── qwen3-sql-final/           (after Stage 2 training)
```

## Next Steps

**Ready to train!** 🚀

1. **Ensure you have GPU access:**
   - Local GPU: Check with `nvidia-smi`
   - Cloud: Spin up GPU instance

2. **Run Stage 1 training:**
   ```bash
   python train_qwen3_lora.py
   ```

3. **Wait ~2-4 hours**

4. **Run Stage 2 training** on our system data

5. **Integrate with Phase 1** virtual database

## Alternative: Skip Training

If you don't have GPU access right now:

1. **Use base Qwen3-0.6B** with few-shot prompting
2. **Use pattern matching** (like `test_model_demo.py`)
3. **Train later** when you have GPU access
4. **Use cloud GPU** for a few dollars

The system works without training - it's just less accurate!

---

**Training Status:** ⏳ Ready to begin
**GPU Required:** Yes (or ~24 hours on CPU)
**Est. Training Time:** 2-4 hours (Stage 1) + 30 min (Stage 2)
**Expected Accuracy:** 85-95% on system queries
