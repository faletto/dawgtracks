# DawgTracks
Tool to generate a UW schedule in iCal format using the MyUW API
## Instructions
### Get your session cookie
1) Visit https://my.uw.edu and log in with your UW NetID
2) Open Inspect Element
3) Go to the Network tab, reload the page, and click on the request named "/" (should be first in the list)
4) Open the Request Headers and copy the value named "Cookie"
### Run the script
`python main.py "[COOKIE]"`<br>
**Make sure the cookie is in quotes!**

## Instructions (alternate) (if you don't trust me with your session cookie)
### Download the MyUW Academics Page
1) Visit https://my.uw.edu/academics and download the page (Ctrl + S or Cmd + S). Ensure you download the page as "Web Page, complete" and **NOT** "Web Page, HTML Only"
2) Copy the path to the file (Should be called "Academics - MyUW.html")
### Run the script
`python main.py --path="/path/to/Academics - MyUW.html"`<br>
This path has to be in quotes unless you remove the spaces from the file name.

## iCalendar
This tool exports an iCalendar file (.ics). To import this file into your calendar app, see the instructions below:<br>
[Google Calendar](https://support.google.com/calendar/answer/37118)<br>
[Apple Calendar (MacOS)](https://support.apple.com/guide/calendar/import-or-export-calendars-icl1023/mac) (On iOS, open the file from the Files app.)