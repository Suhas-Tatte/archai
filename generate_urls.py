import pandas as pd

# =======================
# CONFIG
# =======================
USERNAME = "tahirshafiq398"
REPO = "Archaeology_site_Images_Gujrat"
BRANCH = "main"

BASE_URL = f"https://raw.githubusercontent.com/{USERNAME}/{REPO}/{BRANCH}/"


# =======================
# LOAD DATA
# =======================
file_name = "archAi_withURL.xlsx"

df_structures = pd.read_excel(file_name, sheet_name="Structures")
df_artifacts = pd.read_excel(file_name, sheet_name="Artifacts")


# =======================
# CLEAN NAME
# =======================
def clean_name(name):
    return str(name).replace(" ", "_").replace(".", "").replace(",", "")


# =======================
# STRUCTURES
# =======================
structure_rows = []

for _, row in df_structures.iterrows():
    sid = row['structure_id']
    name = clean_name(row['name'])

    folder = f"images/structures/{sid}_{name}/"

    image1 = BASE_URL + folder + "img1.jpg"
    image2 = BASE_URL + folder + "img2.jpg"
    image3 = BASE_URL + folder + "img3.jpg"

    structure_rows.append({
        "id": sid,
        "type": "structure",
        "name": row['name'],
        "image1": image1,
        "image2": image2,
        "image3": image3
    })


# =======================
# ARTIFACTS
# =======================
artifact_rows = []

for _, row in df_artifacts.iterrows():
    aid = row['artifact_id']
    name = clean_name(row['name'])

    folder = f"images/artifacts/{aid}_{name}/"

    image1 = BASE_URL + folder + "img1.jpg"
    image2 = BASE_URL + folder + "img2.jpg"
    image3 = BASE_URL + folder + "img3.jpg"

    artifact_rows.append({
        "id": aid,
        "type": "artifact",
        "name": row['name'],
        "image1": image1,
        "image2": image2,
        "image3": image3
    })


# =======================
# COMBINE + SAVE
# =======================
final_df = pd.DataFrame(structure_rows + artifact_rows)

final_df.to_csv("db_ready_images.csv", index=False)

print("✅ DB-ready file generated: db_ready_images.csv")