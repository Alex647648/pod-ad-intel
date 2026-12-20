import re,json,sys,html as H
def txt(s): return H.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>','|',s)))
def parse(h, brand):
    out={"brand":brand}
    m=re.search(r'has run ([\d,]+) Facebook and Instagram ads since ([A-Za-z]{3} \d{4}), and ([\d,]+) are live right now\. Its active ads are (\d+)% video, (\d+)% image, (\d+)% carousel\. They reach mostly (\w+) aged ([\d\-–+]+) in ([A-Za-z ]+)\. Most of them send traffic to ([\w\.\-]+)\. Across all ads, Meta reports about ([\d\.]+[KM]?) reach',txt(h))
    if m:
        out.update(total=int(m.group(1).replace(",","")),since=m.group(2),live=int(m.group(3).replace(",","")),video_pct=int(m.group(4)),image_pct=int(m.group(5)),carousel_pct=int(m.group(6)),gender_main=m.group(7),age_main=m.group(8),country_main=m.group(9),domain=m.group(10),reach=m.group(11))
    m=re.search(r'Longest run\|+(\d+)d',txt(h)); out["longest_days"]=int(m.group(1)) if m else None
    i=h.find('id="audience"')
    if i>0:
        sec=txt(h[i:h.find("</section>",i)])
        parts=[p for p in sec.split("|") if p.strip()]
        countries=[];ages=[];gender={}
        mode="c"
        for k,p in enumerate(parts):
            if p=="Top ages": mode="a"; continue
            if p=="Gender": mode="g"; continue
            if p=="Destination" or p.endswith(".com") or p.endswith(".co"): break
            if mode=="c" and re.match(r'^\d+%$',p) and k>=1:
                name=parts[k-1]; countries.append((name,int(p[:-1])))
            if mode=="a" and re.match(r'^\d+%$',p): ages.append((parts[k-1],int(p[:-1])))
            if mode=="g" and re.match(r'^\d+%$',p): gender[parts[k-1].strip()]=int(p[:-1])
        out["countries"]=countries; out["ages"]=ages; out["gender"]=gender
    # monthly new ads
    i=h.find("new ads per month")
    if i>0:
        sec=txt(h[i:i+6000]); out["monthly"]=re.findall(r'([A-Z][a-z]{2} \d{4})\|+([\d,]+)',sec)[:12]
    # headlines table
    i=h.find("ad headlines")
    if i>0:
        sec=txt(h[i:i+8000]); out["headlines"]=re.findall(r'\|([^|]{4,120}?)\|+([\d,]+)\|+(\d+)d\|',sec)[:10]
    # landing pages
    i=h.find("landing pages")
    if i>0:
        sec=txt(h[i:i+6000]); out["landing"]=re.findall(r'\|([\w\.\-]+\.[a-z]{2,}/[^|]*?)\|+(?:Product Page|Landing Page|Collection|Home Page|[A-Za-z ]+)\|+([\d,]+) ads · (\d+)%',sec)[:10]
    return out
if __name__=="__main__":
    h=open(sys.argv[1]).read(); print(json.dumps(parse(h,sys.argv[2]),ensure_ascii=False,indent=1))
