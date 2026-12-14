
import json
from pathlib import Path

# Locate the JSON file
file_path = Path("data/Bank_Data.json")

# Read JSON
with open(file_path, "r", encoding="utf-8") as file:
    data = json.load(file)

# Total records
print("Total records:", len(data))

# First record
print("\nFirst customer:")
print(data[0])

# All available fields
print("\nAvailable fields:")
print(data[0].keys())

# Check data types
print("\nField data types:")

for key, value in data[0].items():
    print(key, ":", type(value).__name__)
