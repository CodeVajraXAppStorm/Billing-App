#!/usr/bin/env python3
"""index.html में GST पॉपअप + पैकेजिंग चार्जेस के बदलाव अपने-आप कर देता है।
इस्तेमाल: python3 apply_changes.py [index.html का रास्ता]
दोबारा चलाने पर कुछ नहीं बिगड़ता (पहले से बदली फाइल को छोड़ देता है)।"""
import re, sys

path = sys.argv[1] if len(sys.argv) > 1 else "index.html"
s = open(path, encoding="utf-8").read()

if "function gstAsk" in s:
    print("index.html में बदलाव पहले से हैं, कुछ नहीं किया।")
    sys.exit(0)

def rep(old, new, count=1, label=""):
    global s
    n = s.count(old)
    if n != count:
        sys.exit("गड़बड़ी: '%s' जगह %d बार मिली (उम्मीद %d)। फाइल नहीं बदली।" % (label or old[:50], n, count))
    s = s.replace(old, new)

# 1. पैकेजिंग का बॉक्स
old = '<div class="form-group"><label>कुरियर चार्जेस (₹) — न हो तो खाली छोड़ें:</label><input type="number" step="0.01" id="courierAmt" placeholder="0"></div>'
rep(old, old + '\n<div class="form-group"><label>पैकेजिंग चार्जेस (₹) — न हो तो खाली छोड़ें:</label><input type="number" step="0.01" id="packAmt" placeholder="0"></div>', 1, "कुरियर बॉक्स")

# 2. saveBill में सेव
old = 'courier:parseFloat(document.getElementById("courierAmt").value)||0,'
rep(old, old + '\npackaging:parseFloat(document.getElementById("packAmt").value)||0,', 1, "saveBill courier")

# 3. खाली करना (saveBill और clearBillForm)
old = 'document.getElementById("courierAmt").value="";'
rep(old, old + '\ndocument.getElementById("packAmt").value="";', 2, "courierAmt खाली करना")

# 4. हिस्ट्री से एडिट
old = 'document.getElementById("courierAmt").value=b.courier||"";'
rep(old, old + '\ndocument.getElementById("packAmt").value=b.packaging||"";', 1, "edit courier")

# 5. हिस्ट्री वाला PDF / WhatsApp
rep('const invEl=document.getElementById("invNo"),curEl=document.getElementById("courierAmt");',
    'const invEl=document.getElementById("invNo"),curEl=document.getElementById("courierAmt"),packEl=document.getElementById("packAmt"),packOld=packEl.value;', 1, "pdfHistoryBill invEl")
old = 'curEl.value=b.courier||"";'
rep(old, old + '\npackEl.value=b.packaging||"";', 1, "pdfHistoryBill curEl")
old = 'cust.value=saved.c;dt.value=saved.d;invEl.value=saved.inv;curEl.value=saved.cur;'
rep(old, old + 'packEl.value=packOld;', 1, "pdfHistoryBill finally")

# 6. openInvoicePreview
rep('function openInvoicePreview(){', 'function openInvoicePreview(gstId){', 1, "openInvoicePreview")
old = 'const courier=isNaN(courierRaw)?0:courierRaw;'
rep(old, old + '\nconst pack=parseFloat(document.getElementById("packAmt").value)||0;', 1, "courier line")

old = '''const taxable=goods+courier;
const cgst=taxable*0.025,sgst=taxable*0.025;
const fmt=v=>{const r=Math.round(v*100)/100;return Number.isInteger(r)?String(r):r.toFixed(2)};
const total=Math.round((taxable+cgst+sgst)*100)/100;'''
new = '''const taxable=goods+courier+pack;
const gOpt=gstFind(gstId||gstLast());
const gParts=gOpt.parts.map(p=>({l:p[0],a:taxable*p[1]/100}));
const fmt=v=>{const r=Math.round(v*100)/100;return Number.isInteger(r)?String(r):r.toFixed(2)};
const total=Math.round((taxable+gParts.reduce((s,p)=>s+p.a,0))*100)/100;
const ex=[];
if(courier)ex.push(["Courier Charges",fmt(courier)]);
if(pack)ex.push(["Packaging Charges",fmt(pack)]);
gParts.forEach(p=>ex.push([p.l,fmt(p.a)]));'''
rep(old, new, 1, "GST गिनती")

# 7. बिल की टेबल की कुरियर/CGST/SGST वाली <tr>
pat = re.compile(r'<tr>(?:(?!</tr>).)*?Courier Charges<br>CGST(?:(?!</tr>).)*</tr>', re.S)
newtr = '''${ex.length?`<tr><td style="${L}${R}"></td><td style="${R}"></td><td style="${R}"></td><td style="${R}text-align:right;padding:6px;font-weight:bold;white-space:nowrap">${ex.map(e=>e[0]).join("<br>")}</td><td style="${R}"></td><td style="${R}text-align:right;padding:6px;font-weight:bold">${ex.map(e=>e[1]).join("<br>")}</td></tr>`:""}'''
s, n = pat.subn(lambda m: newtr, s)
if n != 1:
    sys.exit("गड़बड़ी: कुरियर/CGST वाली पंक्ति %d बार मिली (उम्मीद 1)। फाइल नहीं बदली।" % n)

# 8. GST पॉपअप
old = 'document.getElementById("pdfPreviewBtn").addEventListener("click",openInvoicePreview);'
new = r'''const GST_OPTS=[
{id:"s25",label:"2.5% + 2.5% (CGST + SGST, कुल 5%)",parts:[["CGST 2.5%",2.5],["SGST 2.5%",2.5]]},
{id:"g25",label:"सिर्फ़ 2.5% GST",parts:[["GST 2.5%",2.5]]},
{id:"g5",label:"5% GST",parts:[["GST 5%",5]]},
{id:"g3",label:"3% GST",parts:[["GST 3%",3]]},
{id:"g13",label:"13% GST",parts:[["GST 13%",13]]},
{id:"g18",label:"18% GST",parts:[["GST 18%",18]]},
{id:"none",label:"नो GST",parts:[]}
];
function gstFind(id){return GST_OPTS.find(o=>o.id===id)||GST_OPTS[0]}
function gstLast(){try{return localStorage.getItem("gst_mode")||"s25"}catch(e){return "s25"}}
function gstAsk(){
const ok=Array.from(document.querySelectorAll(".table-row")).some(r=>r.querySelector(".i-name").value.trim()&&!isNaN(parseFloat(r.querySelector(".i-price").value)));
if(!ok){alert("कृपया कम से कम 1 आइटम भरें!");return}
const last=gstLast();
let h='<h3 style="margin:0 0 10px">🧾 GST चुनें</h3>';
GST_OPTS.forEach(o=>{h+='<button type="button" onclick="gstPick(\''+o.id+'\')" style="'+DLG_BTN+';background:'+(o.id===last?"#16a34a":"#2563eb")+';width:100%;margin-bottom:8px">'+o.label+'</button>'});
h+='<button type="button" onclick="secClose()" style="'+DLG_BTN+';background:#64748b;width:100%">रद्द करें</button>';
secDlg(h)
}
function gstPick(id){
try{localStorage.setItem("gst_mode",id)}catch(e){}
secClose();
openInvoicePreview(id)
}
document.getElementById("pdfPreviewBtn").addEventListener("click",gstAsk);'''
rep(old, new, 1, "PDF बटन")

open(path, "w", encoding="utf-8").write(s)
print("✅ सारे बदलाव हो गए:", path)
