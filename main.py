import argparse
import bs4
from icalendar import Calendar, Event, vRecur
from datetime import timedelta
from dateutil import parser as dateparser
import json
import requests
from string import ascii_uppercase, digits

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS = DAYS[0:5]

def extract_schedule_from_html(html : str) -> dict:

    schedule = {}

    soup = bs4.BeautifulSoup(html, "html.parser")

    term_data = soup.find(lambda tag: tag.name == "script" and "window.term_data" in tag.string).string

    schedule["quarter"] = find_between(term_data,"quarter: '", "',")
    schedule["year"] = int(find_between(term_data,"year: '", "',"))
    
    finals = []
    first_day = remove_whitespace(soup.find("button", id="tab-0").string).split("-")[0]
    last_day = remove_whitespace(soup.find("button", id="tab-1").string).split("-")[1] if soup.find("button", id="tab-1") != None else remove_whitespace(soup.find("button", id="tab-0").string).split("-")[1]

    schedule["first_day"] = dateparser.parse(first_day + f" {schedule["year"]} 12:00:00 AM -08").isoformat()
    schedule["last_day"] = dateparser.parse(last_day + f" {schedule["year"]} 11:59:59 PM -08").isoformat()
    

    finalspanel = soup.find("div", id="panel-finals")
    
    finaltimes = list(remove_whitespace(x.string) for x in finalspanel.find_all("div", attrs={"class": "time-cell"}))
    finaltimes = [convert_to_minutes(finaltimes[0]), convert_to_minutes(finaltimes[len(finaltimes) - 1]) + 30]

    for day in WEEKDAYS:
        finalday = finalspanel.find("div", attrs={"aria-labelledby" : day.lower() + "-finals"})
        
        cells = list(finalday.children)

        if day == "Monday":
            first_day_finals = remove_whitespace(cells[0].find("span", attrs={"class": "d-block"}).string)
            schedule["first_day_finals"] = dateparser.parse(first_day_finals + f" {schedule['year']} 12:00:00 AM -08").isoformat()
            schedule["last_day_finals"] = dateparser.parse(first_day_finals.rstrip(digits) + str(
                int(first_day_finals.upper().lstrip(ascii_uppercase)) + 4) + f" {schedule['year']} 11:59:59 PM -08").isoformat()

        cells = cells[2::]
        
        if finaltimes[0] + (30 * len(cells)) != finaltimes[1]:
            raise ValueError("Sanity check failed - Start time + time cells does not equal end time")

        filledcells = []
        for cell in cells:                                     
            if len(cell.find_all("a")) > 0:
                filledcells.append(cell)

        for filledcell in filledcells:
            final = {}
            links = filledcell.find_all("a")
            final["id"] = remove_whitespace(links[0].string)

            final["location"] = {
                # "gmaps" : links[1].attrs["href"],
                "building" : links[1].string.replace("  ","").replace("\n","").split(" ")[0],
                "room" : links[1].string.replace("  ","").replace("\n","").split(" ")[1]        
            }
            final["day"] = (dateparser.parse(schedule["first_day_finals"]) + timedelta(WEEKDAYS.index(day))).isoformat()
            final["start_time"] = finaltimes[0] + (30 * cells.index(filledcell))

            # This monstrosity of a line gets the height of the final cell (assuming height is the first element of "style")
            # Then divides by 35 (pixel height per cell) then multiplies by 30 (minutes per cell)
            final["end_time"] = final["start_time"] + (
                round(float(filledcell.find("div",attrs={"class" : ["course-section flex-fill"]}).attrs["style"].split(";")[0].split(":")[1].lstrip().rstrip("px")) / 35 * 30))
            finals.append(final)
    schedule["finals"] = finals   


    coursetags = soup.find_all("div", course="[object Object]")
    courses = []
    for coursetag in coursetags:

        courseid = remove_whitespace(coursetag.find("h2", ["h5", "mb-0", "text-dark-beige", "myuw-font-encode-sans"]).string)
        coursetitle = list(coursetag.find(lambda tag: tag.name == "div" and len(tag.attrs) == 0 
                and next(tag.children).attrs["class"] == ["h5", "mb-0", "text-dark-beige", "myuw-font-encode-sans"]).children)[2].string

        days = []
        daytags = coursetag.find_all(lambda tag : tag.has_attr("headers") and tag.attrs["headers"][0].startswith("days"))
        for tag in daytags:
            days_for_time = []
            for day in DAYS:
                if day in str(tag):
                    days_for_time.append(day)
            days.append(days_for_time)
       

        timetags = coursetag.find_all(lambda tag : tag.has_attr("headers") and tag.attrs["headers"][0].startswith("time"))
        
        start_times = []
        end_times = []

        for timetag in timetags:
            time = remove_whitespace(timetag.string)
            start_time = convert_to_minutes(time.split("–")[0] + ("PM" if "PM" in time else "AM"))
            end_time = convert_to_minutes(time.split("–")[1])
            # Edge case where class crosses from AM to PM
            # There may be a better way to handle this but this works
            if start_time > end_time:
                start_time -= (12 * 60)
            start_times.append(start_time)
            end_times.append(end_time)


        locations = []
        loctags = coursetag.find_all(lambda tag : tag.has_attr("headers") and tag.attrs["headers"][0].startswith("location"))

        for loctag in loctags:
            location = {}
            # location["gmaps"] = loctag.find("a").attrs["href"]
            location["building"] = loctag.find("a").string
            location["room"] = remove_whitespace(list(loctag.find("a").parent.parent.children)[2].next_element.next_element)
            locations.append(location)

        if len(start_times) != len(end_times) != len(locations): 
            raise ValueError("Sanity check failed: More/less start times than end times than locations")
        
        for i in range(len(start_times)):
            course = {}
            course["id"] = courseid
            course["title"] = coursetitle
            course["days"] = days[i]
            course["start_time"] = start_times[i]
            course["end_time"] = end_times[i]
            course["location"] = locations[i]
            courses.append(course)

    schedule["courses"] = courses
    return schedule

def extract_schedule_from_api(api):
    schedule = {}
    schedule["year"] = api["year"]
    schedule["quarter"] = api["quarter"]
    schedule["first_day"] = dateparser.parse(api["term"]["first_day_quarter"] + " 12:00:00 AM -08").isoformat()
    schedule["last_day"] = dateparser.parse(api["term"]["last_day_instruction"]+ " 11:59:59 PM -08").isoformat()
    last_day_finals = dateparser.parse(api["term"]["last_final_exam_date"]+ " 12:00:00 AM -08") - timedelta(seconds=1)
    first_day_finals = last_day_finals - timedelta(days=4,hours=23,minutes=59,seconds=59)
    schedule["first_day_finals"] = first_day_finals.isoformat()
    schedule["last_day_finals"] = last_day_finals.isoformat()
    
    finals = []
    courses = []

    for section in api["sections"]:
        if (all(x in section["final_exam"].keys() for x in ["building","room_number","start_date","end_date"])):
            final = {}
            final["id"] = f"{section["curriculum_abbr"]} {section["course_number"]} {section["section_id"]}"
            final["title"] = section["course_title"]
            
            final["location"] = {
                "building" : section["final_exam"]["building"],
                "room" : section["final_exam"]["room_number"]
            }
            start_time = dateparser.parse(section["final_exam"]["start_date"] + " -08")
            end_time = dateparser.parse(section["final_exam"]["end_date"] + " -08")
            day = dateparser.parse(start_time.date().isoformat() + " 12:00:00AM -08")

            final["day"] = day.isoformat()
            final["start_time"] = int((start_time - day).total_seconds() / 60)
            final["end_time"] = int((end_time - day).total_seconds() / 60)
            finals.append(final)

        for meeting in section["meetings"]:
            if (not any([meeting["no_meeting"], meeting["wont_meet"], meeting["building_tbd"]]
                ) and all([meeting["start_time"], meeting["end_time"]])):
                course = {}
                course["id"] = f"{section["curriculum_abbr"]} {section["course_number"]} {section["section_id"]}"
                course["title"] = section["course_title"]
                course["days"] = list(day for day in DAYS if meeting["meeting_days"][day.lower()] == True) 
                course["start_time"] = int(meeting["start_time"].split(":")[0]) * 60 + int(meeting["start_time"].split(":")[1])
                course["end_time"] = int(meeting["end_time"].split(":")[0]) * 60 + int(meeting["end_time"].split(":")[1])
                course["location"] = {
                    "building" : meeting["building"],
                    "room" : meeting["room"]
                }
                courses.append(course)
        
    schedule["courses"] = courses
    schedule["finals"] = finals
    return schedule



def generate_ical(schedule):
    with open("buildings.json") as file:
        building_locations = json.load(file)

    cal = Calendar()
    # TODO: Make these datetime objects in schedule instead of ISO strings, no reason for this
    first_day_datetime = dateparser.parse(schedule["first_day"])
    last_day_datetime = dateparser.parse(schedule["last_day"])
    for course in schedule["courses"]:
        event = Event()
        if len(course["days"]) == 0: continue
        fd_index = first_day_datetime.isoweekday()
        first_day_deltas = []

        for day in course["days"]:
            first_day_delta = dateparser.parse(day).isoweekday() - fd_index
            if first_day_delta < 0: first_day_delta = 7 + first_day_delta
            first_day_deltas.append(first_day_delta)
        
      
        days_before_first = []
        days_after_first = []

        for day in course["days"]:
            if (DAYS.index(day) + 1) < first_day_datetime.isoweekday():
                days_before_first.append(day)
            else:
                days_after_first.append(day)
        days_after_first.extend(days_before_first)

        event.add("DTSTART", first_day_datetime + timedelta(min(first_day_deltas),minutes=course["start_time"]))
        event.add("DTEND", first_day_datetime + timedelta(min(first_day_deltas),minutes=course["end_time"]))
        event.add("SUMMARY", f"{course["id"]} {course["location"]["building"]} {course["location"]["room"]}")
        event.add("RRULE",vRecur({"FREQ": "WEEKLY", "WKST": "SU", "UNTIL" : last_day_datetime,"BYDAY" : list(x[:2] for x in days_after_first) }))
        event.add("TRANSP", "OPAQUE")
        event.add("STATUS","CONFIRMED")
        event.add("LOCATION", next((building for building in building_locations if building["facCode"] == course["location"]["building"]), {"address":[""]})["address"])
        
        cal.add_component(event)

    for final in schedule["finals"]:
        event = Event()

        event.add("DTSTART", dateparser.parse(final["day"]) + timedelta(minutes=final["start_time"]))
        event.add("DTEND", dateparser.parse(final["day"]) + timedelta(minutes=final["end_time"]))
        event.add("SUMMARY", f"{final["id"]} {final["location"]["building"]} {final["location"]["room"]}")
        event.add("TRANSP", "OPAQUE")
        event.add("STATUS","CONFIRMED")
        event.add("LOCATION", next((building for building in building_locations if building["facCode"] == final["location"]["building"]), {"address":[""]})["address"])

        cal.add_component(event)
    
    with open(f"uw{schedule["quarter"]}{schedule["year"]}.ics", "wb") as calfile:
        calfile.write(cal.to_ical())

    

def remove_whitespace(string : str) -> str:
    return string.replace("\n", "").replace(" ", "")

# Converts time into number of minutes after 12:00am for easier time math
def convert_to_minutes(timestring: str) -> int:
    timestring = timestring.lower()
    pm : int = (12 * 60) if "pm" in timestring else 0
    timestring = timestring.rstrip("apm").split(":")
    return (int(timestring[0]) % 12) * 60 + (int(timestring[1]) if len(timestring) > 1 else 0) + pm

def find_between(string : str, start : str, end : str) -> str:
    return string.split(start)[1].split(end)[0]

def main():
    parser = argparse.ArgumentParser(
        prog="dawgtracks",
        description="Tool to generate a UW schedule in iCal format using the MyUW API",
        epilog="See the README for help."
    )
    parser.add_argument("cookie", nargs="?", default="nocookie")
    parser.add_argument("-p", "--path")

    args = parser.parse_args()
    if args.cookie == "nocookie":
        if args.path != None:
            with open(args.path) as file:
                schedule = extract_schedule_from_html(file.read())
        else:
            print("[!] No path or cookie specified. See the README for help.")
            return
    else:

        r = requests.get("https://my.uw.edu/api/v1/schedule/current", headers={"Cookie" : args.cookie})
        if r.headers["content-type"] != "application/json":
            print("[!] Invalid cookie. Please ensure your cookie is surrounded by quotes (\"\").")
            return
        schedule = extract_schedule_from_api(r.json())

    generate_ical(schedule)


if __name__ == "__main__":
    main()