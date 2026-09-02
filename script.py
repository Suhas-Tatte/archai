import pandas as pd
import urllib.parse

FILE = "archAi.xlsx"

# -------------------------------
# CLEAN NAME
# -------------------------------
def clean_name(name):
    if pd.isna(name):
        return ""
    return str(name).strip()

# -------------------------------
# GOOGLE IMAGE LINK
# -------------------------------
def get_google_link(query):
    encoded = urllib.parse.quote(query)
    return f"https://www.google.com/search?tbm=isch&q={encoded}"

# -------------------------------
# LOAD DATA
# -------------------------------
structures = pd.read_excel(FILE, sheet_name="Structures")
artifacts = pd.read_excel(FILE, sheet_name="Artifacts")

image_rows = []
image_id = 101

# -------------------------------
# STRUCTURES
# -------------------------------
for _, row in structures.iterrows():
    name = clean_name(row["name"])
    sid = row["structure_id"]
    district = str(row.get("district", ""))
    state = str(row.get("state", ""))

    query = f"{name} {district} {state} India"

    url = get_google_link(query)

    image_rows.append({
        "image_id": f"I{image_id}",
        "artifact_id": "",
        "structure_id": sid,
        "file_path": url,
        "description": name
    })

    image_id += 1

# -------------------------------
# ARTIFACTS
# -------------------------------
for _, row in artifacts.iterrows():
    name = clean_name(row["name"])
    aid = row["artifact_id"]
    district = str(row.get("district", ""))
    state = str(row.get("state", ""))

    query = f"{name} {district} {state} India artifact"

    url = get_google_link(query)

    image_rows.append({
        "image_id": f"I{image_id}",
        "artifact_id": aid,
        "structure_id": "",
        "file_path": url,
        "description": name
    })

    image_id += 1

# -------------------------------
# SAVE IMAGES
# -------------------------------
df = pd.DataFrame(image_rows)

with pd.ExcelWriter(FILE, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
    df.to_excel(writer, sheet_name='Images', index=False)

print("\nDONE ✅ Google image links generated")