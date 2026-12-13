import requests

URLFINDIC = "https://findic.cl/api/"

data = requests.get(URLFINDIC)

answer = data.json

print(answer)