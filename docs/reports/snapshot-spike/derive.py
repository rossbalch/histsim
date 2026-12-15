import re,sys
files="events peoples looks settlements climate hazards woods trade seafaring economy mining tongues raids disease culture realms landchange magic characters politics faiths society goods spoken grammar sounds wordcraft spelling foundations annals names words lanes seapath world engine maths wider culture_words".split()
for f in files:
    p=f'src/{f}.rs'
    try: s=open(p,encoding='utf-8').read()
    except: print('skip',f); continue
    out=[];n=0
    for line in s.split('\n'):
        if re.match(r'^\s*(pub(\([a-z]+\))? )?(struct|enum) \w+',line) and not line.strip().endswith(';'):
            ind=re.match(r'^\s*',line).group(0)
            out.append(ind+'#[derive(serde::Serialize)]'); n+=1
        out.append(line)
    open(p,'w',encoding='utf-8').write('\n'.join(out)); print(f,n)
