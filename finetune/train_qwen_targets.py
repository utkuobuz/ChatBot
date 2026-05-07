from datasets import load_dataset
from unsloth import FastLanguageModel
from trl import SFTTrainer
from transformers import TrainingArguments

MODEL_NAME = "unsloth/Qwen2.5-7B-Instruct-bnb-4bit"
DATA_PATH = "/workspace/sqlcoder/data/finetune_targets_20k_cleaned.jsonl"
OUT_DIR = "/root/finetune_qwen/qwen25_targets_lora"

# Disk/indirme sorunlari icin env'leri script icinde de sabitleyelim
import os
os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
os.environ["HF_XET_HIGH_PERFORMANCE"] = "0"
os.environ["HF_HOME"] = "/dev/shm/hf"
os.environ["HUGGINGFACE_HUB_CACHE"] = "/dev/shm/hf/hub"
os.environ["TRANSFORMERS_CACHE"] = "/dev/shm/hf/transformers"
os.environ["TMPDIR"] = "/dev/shm/tmp"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=MODEL_NAME,
    max_seq_length=1024,
    load_in_4bit=True,
)

model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=32,
    lora_dropout=0.0,  # Unsloth hizli patch icin ideal
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    bias="none",
    use_gradient_checkpointing="unsloth",
)

ds = load_dataset("json", data_files=DATA_PATH, split="train")

def fmt(ex):
    m = ex["messages"]
    return {
        "text": (
            f"<|im_start|>system\n{m[0]['content']}<|im_end|>\n"
            f"<|im_start|>user\n{m[1]['content']}<|im_end|>\n"
            f"<|im_start|>assistant\n{m[2]['content']}<|im_end|>"
        )
    }

ds = ds.map(fmt, remove_columns=ds.column_names)

trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=ds,
    dataset_text_field="text",
    max_seq_length=1024,
    args=TrainingArguments(
        output_dir=OUT_DIR,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=16,
        learning_rate=2e-4,
        num_train_epochs=2,
        logging_steps=10,

        # Checkpoint I/O hatalarini azaltmak icin:
        save_steps=1000,
        save_total_limit=1,
        save_only_model=True,

        # Alternative (hala patlarsa bunu ac):
        # save_strategy="no",

        bf16=True,
        optim="adamw_torch",
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        report_to="none",
    ),
)

# Kaldigi checkpoint'ten devam etsin
trainer.train(resume_from_checkpoint=True)

model.save_pretrained(OUT_DIR)
tokenizer.save_pretrained(OUT_DIR)
print("Done:", OUT_DIR)