# debug modify by importing? rerun file with prints inserted limited
import json
exec(open('solve_part1.py').read().replace("solutions=[]", "print('buckets orig sizes', [len(b) for b in orig_buckets]); print('msg scopes',[(m[0],len(m[1])) for m in messages]); solutions=[]").replace("print('num solutions',len(solutions),'enum time',time.time()-t1)", "print('num solutions',len(solutions),'enum time',time.time()-t1)\nprint('first orig scopes', orig_buckets[0][:2])"))
