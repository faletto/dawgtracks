import bs4
import json
import requests
import time

## HOW TO USE THE LOCATION SCRAPER
## (This shouldn't be necessary unless UW has added a new building that isn't in buildings.json)
# 1) Visit https://facilities.uw.edu/bldg and log in with your UW NetID
# 2) Open Inspect Element 
# 3) Go to the Network tab, reload the page, and click on the request named "bldg" (should be first in the list)
# 4) Open the Request Headers and copy the value named "Cookie"
# 5) Paste the cookie into the COOKIE variable below
# 6) Run the script

def main():

    COOKIE = ""


    r = requests.get(f"https://facilities.uw.edu/bldg", headers={"Cookie":COOKIE})
    if r.status_code != 200:
        raise RuntimeError("Update Cookie")

    buildings = []

    soup = bs4.BeautifulSoup(r.content, "html.parser")
    
    last : bs4.Tag = int(next(soup.find("li",attrs={"class":["pager-last"]}).children).attrs["href"].split("=")[1])
    
    for i in range(last + 1):
        if i > 0:
            r = requests.get(f"https://facilities.uw.edu/bldg?page={i}", headers={"Cookie":COOKIE})
            soup = bs4.BeautifulSoup(r.content, "html.parser")

        table = soup.find("tbody")
        for item in table.contents:
            if item.name != "tr": continue
            building = {}
            link = item.contents[3].a
            building["facNum"] = link.attrs["href"].split("/bldg/")[1]
            building["facCode"] = link.string.split("[")[1].rstrip("]")
            buildings.append(building)
        print(f"page {i} done")
        time.sleep(0.2)

    for building in buildings:
        r = requests.get(f"https://facilities.uw.edu/bldg/{building["facNum"]}", headers={"Cookie":COOKIE})
        soup = bs4.BeautifulSoup(r.content, "html.parser")
        try:
            address = soup.find("div",attrs={"class":["street-block"]}).get_text()
            address += "\n"
            address += soup.find("div", attrs={"class": ["addressfield-container-inline", "locality-block"]}).get_text()
            building["address"] = address
            print(f"completed building {building["facCode"]}")
            time.sleep(0.2)
        except:
            print("Error with facnum " + building["facNum"])
            building["address"] = "N/A"

    with open("buildings.json", "w") as file:
        json.dump(buildings, file)

def get_buildings_from_json() -> dict:
    with open("buildings.json") as file:
        return json.loads(file.read())


if __name__ == "__main__":
    main()