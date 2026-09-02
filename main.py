import time
import requests

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

from github import Github
from getpass import getpass


# =======================
# GITHUB LOGIN
# =======================
GITHUB_TOKEN = getpass("Enter GitHub Token: ")
g = Github(GITHUB_TOKEN)

repo = g.get_repo("tahirshafiq398/Archaeology_site_Images_Gujrat")


# =======================
# SELENIUM SETUP
# =======================
chrome_options = Options()
chrome_options.add_argument("--start-maximized")

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=chrome_options
)


# =======================
# CLEAN NAME
# =======================
def clean_name(name):
    return (
        str(name)
        .replace(" ", "_")
        .replace(".", "")
        .replace(",", "")
        .replace('"', "")
        .replace("/", "_")
        .replace(":", "")
    )


# =======================
# UPLOAD TO GITHUB
# =======================
def upload_to_github(path, content):
    try:
        repo.create_file(path, "upload image", content)
        print(f"✅ Uploaded: {path}")

    except:
        print(f"⚠️ Skipped: {path}")


# =======================
# ARTIFACT SEARCHES
# =======================
artifacts = [

    # 🏛️ Indus Valley / Harappan Artifacts
    '"Dholavira Signboard" Harappan script artifact Gujarat',
    '"Lothal" "Carnelian Beads" Indus Valley artifact',
    '"Terracotta Horse" Lothal excavation Gujarat',
    '"Copper Dog" Lothal Harappan artifact',
    '"Steatite Unicorn Seal" Lothal Gujarat',
    '"Chess-like Game Pieces" Lothal Indus Valley',
    '"Ivory Scale" Lothal Harappan measuring tool',
    '"Plumb Bob" Lothal artifact',
    '"Shell Bangles" Dholavira artifact',
    '"Terracotta Boat" model Lothal Gujarat',
    '"Copper Fish Hooks" Lothal Gujarat',
    '"Chert Cubical Weights" Dholavira Indus Valley',
    '"Gold Micro-beads" Lothal excavation',
    '"Terracotta Mummy" model Lothal',
    '"Copper Mirror" Dholavira Harappan artifact',
    '"Faience Beads" Gola Dhoro Bagasra Gujarat',
    '"Steatite Button Seals" Desalpur Gujarat',
    '"Terracotta Cart Wheels" Lothal toy artifact',
    '"Hemispherical Copper Bowls" Lothal',
    '"Perforated Jar" Lothal pottery',
    '"Harappan Fire Altars" Lothal excavation',
    '"Stone Drill Bits" Dholavira artifact',
    '"Terracotta Sling Balls" Dholavira',
    '"Copper Celts" Lothal artifact',
    '"Burial Urns" Lothal Harappan cemetery',

    # 📜 Ancient Epigraphy & Relics
    '"Junagadh Rock Inscription of Rudradaman" Gujarat',
    '"Ashokan Rock Edicts" Girnar Junagadh',
    '"Skandagupta Inscription" Junagadh rock',
    '"Maitraka Dynasty Copper Plates" Valabhi',
    '"Devnimori" "Relic Casket" Buddhist steatite',
    '"Devnimori" "Terracotta Buddha Head" Gujarat',
    '"Ghoomli Copper Plate Grants" Gujarat',

    # 🪙 Numismatics
    '"Kshatrapa Silver Coins" Western Satraps Gujarat',
    '"Kumaragupta I" silver coins Gujarat type',
    '"Chaulukya Dynasty" gold coins Gujarat',
    '"Maitraka" silver coins Valabhi',
    '"Sultanate of Gujarat" Silver Tankas coin',

    # 🗿 Medieval Sculptures & Bronzes
    '"Akota Hoard" Bronze Jain images',
    '"Jivantasvami" bronze Akota hoard Baroda',
    '"Vishnu Dasavatara" sculptures Rani ki Vav',
    '"Modhera Sun Temple" pillar carvings Gujarat',
    '"Solanki Era" Marble Tirthankara Taranga',
    '"Shamlaji" Schist Sculptures Matrikas',
    '"Navlakha Temple" Ghumli sculptural fragments',
    '"Sidi Saiyyed Mosque" "Tree of Life" Jali',

    # 🏺 Prehistoric, Maritime, Misc.
    '"Langhnaj" Microliths Mesolithic Gujarat',
    '"Chalcedony Blades" Bagasra excavation',
    '"Conch Shell Ladles" Bet Dwarka',
    '"Stone Anchors" Bet Dwarka marine archaeology',
    '"Red Polished Ware" Amreli excavation',
    '"Painted Grey Ware" Gujarat archaeology pottery',
    '"Banded Agate Beads" Khambhat historical artifact',

    # 🏰 Historical, Wooden & Textile
    '"Ancient Wooden Doors" Somnath Temple',
    '"Kalpasutra manuscript" Jain Patan',
    '"Historic Patola Looms" Patan Gujarat',
    '"Silver Repousse Shields" Kutch historic',
    '"Nilam Tope" Uparkot cannon',
    '"Manek Burj" Foundation Stone Ahmedabad',
    '"Sarkhej Roza" brass lamps artifact',
    '"Carved Wooden Brackets" Haveli Ahmedabad architecture',
    '"Vaghela Dynasty Inscriptions" Dabhoi',
    '"Historic Mata ni Pachedi" textile artifact Gujarat',
    '"Antique Rogan Art Wooden Blocks" Kutch',
    '"Historic Beadwork Torans" Kutch',
    '"Rani No Hajiro" Silk Brocades historic'
]


# =======================
# MAIN LOOP
# =======================
for artifact in artifacts:

    try:

        query = artifact

        bing_url = f"https://www.bing.com/images/search?q={query}"

        folder_name = clean_name(artifact)[:100]

        folder_path = f"artifact2.0/{folder_name}"

        print(f"\n🔍 Downloading: {artifact}")

        driver.get(bing_url)

        time.sleep(3)

        thumbnails = driver.find_elements(By.CSS_SELECTOR, "img.mimg")

        count = 0

        for thumb in thumbnails:

            try:

                src = thumb.get_attribute("src")

                if src and src.startswith("http"):

                    try:

                        img_data = requests.get(
                            src,
                            timeout=10
                        ).content

                        file_path = (
                            f"{folder_path}/img{count+1}.jpg"
                        )

                        upload_to_github(
                            file_path,
                            img_data
                        )

                        count += 1

                        if count == 3:
                            break

                    except:
                        continue

            except:
                continue

        print(f"✅ Finished: {artifact}")

    except:
        print(f"❌ Failed: {artifact}")
        continue


# =======================
# CLOSE DRIVER
# =======================
driver.quit()

print("\n✅ ALL DONE!")