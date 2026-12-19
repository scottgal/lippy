import re

def words(s):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*",s.lower().replace("’","'"))

def edits(a,b):
    costs=list(range(len(b)+1))
    for x in a:
        new=[costs[0]+1]
        for j,y in enumerate(b):
            new.append(min(costs[j]+(x!=y),costs[j+1]+1,new[-1]+1))
        costs=new
    return costs[-1]
