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


def pilot_reference(root, clip):
    """Pilot and later windows sometimes have a second copy of the same caption."""
    sample, corpus = [root/'data'/folder/'references'/(clip+'.txt')
                      for folder in ('samples', 'corpus')]
    if not sample.is_file():
        return words(corpus.read_text())
    truth = words(sample.read_text())
    if corpus.is_file() and words(corpus.read_text()) != truth:
        raise ValueError(f'Conflicting references for {clip}')
    return truth
