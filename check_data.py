"""Run after copying the dataset into data/: confirms field names were understood."""
import core as c
print("restaurant fields:",list(next(iter(c.R.values()))))
print("dish fields:",list(next(iter(c.D.values()))))
for diet in("veg","jain","eggetarian","nonveg"):
    print(diet,"dishes allowed:",sum(not c.violation(d,{"diet":diet}) for d in c.D.values()),"of",len(c.D))
print("with allergens:",sum(bool(c.words(d.get("allergens"))) for d in c.D.values()))
print("open restaurants:",sum(c.is_open(r) for r in c.R.values()),"of",len(c.R))
