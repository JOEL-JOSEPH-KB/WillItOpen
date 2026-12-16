import csv

with open("data.csv", encoding="utf-8") as source:
    scores = [int(row["score"]) for row in csv.DictReader(source)]

print(sum(scores) / len(scores))
