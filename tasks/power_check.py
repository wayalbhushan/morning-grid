# How often would a paired 8-day test find a real gain? Toy: play hit = Bernoulli, day effect shared by both arms.
import random
random.seed(1)
def run(a,b,days,puz,sims=1500,boots=300,sd=.10):
    win=0
    for _ in range(sims):
        d=[]
        for _ in range(days):
            e=random.gauss(0,sd); n=3*puz
            pa=min(max(a+e,.02),.98); pb=min(max(b+e,.02),.98)
            d.append((sum(random.random()<pb for _ in range(n))-sum(random.random()<pa for _ in range(n)))/n)
        m=sorted(sum(random.choices(d,k=days))/days for _ in range(boots))
        win+= m[int(.025*boots)]>0
    return win/sims
for a,b in ((.48,.61),(.48,.75),(.40,.75)):
    print(a,b,{f'{p} puzzle/day':round(run(a,b,8,p),2) for p in (1,2,3)})
