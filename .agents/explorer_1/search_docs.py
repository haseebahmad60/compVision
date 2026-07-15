import os

files = ["ARCHITECTURE.md", "DESIGN_REVIEW.md", "IMPLEMENTATION_GUIDE.md", "ORIGINAL_REQUEST.md"]
terms = ["flame", "tiger", "rising", "ninth"]

for f in files:
    path = os.path.join(r"D:\compVision", f)
    if not os.path.exists(path):
        continue
    print(f"=== {f} ===")
    with open(path, encoding="utf-8") as file:
        lines = file.readlines()
        for idx, line in enumerate(lines):
            for term in terms:
                if term in line.lower():
                    print(f"{idx+1}: {line.strip()}")
                    break
