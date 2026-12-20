#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# GST popup + packaging charges patcher for the supplied invoice app.
# Usage: python3 apply_changes.py [path/to/index.html]
# A .bak copy is created before writing. All anchors are checked first.

import re
import shutil
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "index.html")
if not path.is_file():
    raise SystemExit(f"फाइल नहीं मिली: {path}")
s = path.read_text(encoding="utf-8")

def replace_once(old, new, label):
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"गड़बड़ी: {label} का anchor {count} बार मिला (उम्मीद 1)। index.html नहीं बदली गई।")
    s = s.replace(old, new, 1)

if "function gstAsk" in s or "GST_PICKER_PATCH_V2" in s:
    raise SystemExit("इस index.html में GST popup पहले से मौजूद है। डबल बदलाव से बचने के लिए स्क्रिप्ट रोकी गई।")

# 1) Packaging field on the main bill page.
replace_once(
    '<div class="form-group"><label>कुरियर चार्जेस (₹) — न हो तो खाली छोड़ें:</label><input type="number" step="0.01" id="courierAmt" placeholder="0"></div>',
    '<div class="form-group"><label>कुरियर चार्जेस (₹) — न हो तो खाली छोड़ें:</label><input type="number" step="0.01" id="courierAmt" placeholder="0"></div>\n<div class="form-group"><label>पैकेजिंग चार्जेस (₹) — न हो तो खाली छोड़ें:</label><input type="number" step="0.01" id="packAmt" placeholder="0"></div>',
    "मुख्य बिल में Packaging Charges"
)

# 2) Replace saveBill as one complete function, preserving existing validation/storage.
save_start = s.find("function saveBill(){")
save_end = s.find("\nfunction escapeHtml", save_start)
if save_start < 0 or save_end < 0:
    raise SystemExit("गड़बड़ी: saveBill() का पूरा हिस्सा नहीं मिला। index.html नहीं बदली गई।")

save_fn = r'''function saveBill(){
const name=document.getElementById("custName").value.trim();
const rawDate=document.getElementById("billDate").value;
if(!name){alert("कृपया कस्टमर का नाम लिखें!");return}
if(!rawDate){alert("कृपया तारीख चुनें!");return}
const formattedDate=new Date(rawDate+"T00:00:00").toLocaleDateString("hi-IN");
const items=[];
let total=0;
document.querySelectorAll(".table-row").forEach(row=>{
const itemName=row.querySelector(".i-name").value.trim();
const qtyText=row.querySelector(".i-qty").value.trim();
const rate=parseFloat(row.querySelector(".i-price").value);
if(itemName&&!isNaN(rate)){
items.push({name:itemName,qty:qtyText,price:rate,amount:rate});
total+=rate;
}
});
if(items.length===0){alert("कृपया कम से कम 1 आइटम भरें!");return}
const list=JSON.parse(localStorage.getItem("my_bills")||"[]");
const savedId=Date.now();
const savedBill={
id:savedId,
customer:name,
date:formattedDate,
rawDate:rawDate,
invNo:document.getElementById("invNo").value.trim(),
courier:parseFloat(document.getElementById("courierAmt").value)||0,
packaging:parseFloat(document.getElementById("packAmt").value)||0,
items:items,
total:total
};
list.push(savedBill);
localStorage.setItem("my_bills",JSON.stringify(list));
alert("✅ बिल सफलतापूर्वक सेव हो गया है!");
document.getElementById("custName").value="";
document.getElementById("invNo").value="";
document.getElementById("courierAmt").value="";
document.getElementById("packAmt").value="";
document.querySelectorAll(".i-name,.i-qty,.i-price").forEach(el=>el.value="");
document.getElementById("totalTxt").innerText="0.00";
// Save के बाद भी GST chooser खुलेगा; बिल History से पढ़ा जाएगा।
pdfHistoryBill(savedId);
}'''
s = s[:save_start] + save_fn + s[save_end:]

# 3) History PDF loads a stored bill, shows the GST picker, then restores form.
hist_start = s.find("function pdfHistoryBill(id){")
hist_end = s.find("\n/* ===== हिस्ट्री से बिल एडिट करना ===== */", hist_start)
if hist_start < 0 or hist_end < 0:
    raise SystemExit("गड़बड़ी: pdfHistoryBill() का पूरा हिस्सा नहीं मिला। index.html नहीं बदली गई।")

hist_fn = r'''function pdfHistoryBill(id,options){
const b=histFind(id);
if(!b)return;
options=options||{};
const cust=document.getElementById("custName"),dt=document.getElementById("billDate");
const rowsNow=()=>Array.from(document.querySelectorAll(".table-row"));
const invEl=document.getElementById("invNo"),curEl=document.getElementById("courierAmt");
const packEl=document.getElementById("packAmt");
const saved={
c:cust.value,d:dt.value,inv:invEl.value,cur:curEl.value,
pack:packEl?packEl.value:"",
rows:rowsNow().map(r=>[r.querySelector(".i-name").value,r.querySelector(".i-qty").value,r.querySelector(".i-price").value])
};
const items=b.items||[];
const box=document.getElementById("rows-container");
rowsNow().forEach(r=>{
r.querySelector(".i-name").value="";
r.querySelector(".i-qty").value="";
r.querySelector(".i-price").value="";
});
while(rowsNow().length<items.length){
const c=box.querySelector(".table-row").cloneNode(true);
c.setAttribute("data-extra","1");
box.appendChild(c);
}
cust.value=b.customer||"";
invEl.value=b.invNo||"";
curEl.value=b.courier||"";
if(packEl)packEl.value=b.packaging||"";
dt.value=billISO(b);
rowsNow().forEach((r,i)=>{
const it=items[i];
if(!it)return;
r.querySelector(".i-name").value=it.name||"";
r.querySelector(".i-qty").value=it.qty||"";
r.querySelector(".i-price").value=(it.price===undefined||it.price===null)?"":it.price;
});
let restored=false;
const restore=()=>{
if(restored)return;
restored=true;
document.querySelectorAll(".table-row[data-extra]").forEach(r=>r.remove());
cust.value=saved.c;dt.value=saved.d;invEl.value=saved.inv;curEl.value=saved.cur;
if(packEl)packEl.value=saved.pack;
rowsNow().forEach((r,i)=>{
const v=saved.rows[i]||["","",""];
r.querySelector(".i-name").value=v[0];
r.querySelector(".i-qty").value=v[1];
r.querySelector(".i-price").value=v[2];
});
calcTotal();
};
if(options.skipGst){
try{openInvoicePreview(gstLast())}finally{restore()}
}else{
gstAsk(
function(gstId){try{openInvoicePreview(gstId)}finally{restore()}},
function(){try{openInvoicePreview("none")}finally{restore()}}
);
}
}'''
s = s[:hist_start] + hist_fn + s[hist_end:]

# 4) Clear packaging on form reset and load it when editing a history bill.
replace_once(
    'document.getElementById("courierAmt").value="";\ndocument.querySelectorAll(".i-name,.i-qty,.i-price").forEach(el=>{el.value="";el.removeAttribute("data-auto")});',
    'document.getElementById("courierAmt").value="";\nif(document.getElementById("packAmt"))document.getElementById("packAmt").value="";\ndocument.querySelectorAll(".i-name,.i-qty,.i-price").forEach(el=>{el.value="";el.removeAttribute("data-auto")});',
    "clearBillForm में Packaging खाली करना"
)
replace_once(
    'document.getElementById("courierAmt").value=b.courier||"";',
    'document.getElementById("courierAmt").value=b.courier||"";\nif(document.getElementById("packAmt"))document.getElementById("packAmt").value=b.packaging||"";',
    "editHistoryBill में Packaging भरना"
)

# 5) History card totals include charges (old bills without packaging remain supported).
replace_once(
    '''function billTotal(b){
const t=Number(b&&b.total);
if(!isNaN(t)&&t>0)return t;
return (b.items||[]).reduce((s,i)=>s+(Number(i.price)||0),0)
}''',
    '''function billTotal(b){
const goods=(b&&Array.isArray(b.items)?b.items:[]).reduce((s,i)=>s+(Number(i.price)||0),0);
const courier=Number(b&&b.courier)||0;
const packaging=Number(b&&b.packaging)||0;
return goods+courier+packaging;
}''',
    "History billTotal"
)

# 6) GST is calculated ONLY on item value. Courier/packaging are added after GST.
preview_start = s.find("function openInvoicePreview(){")
preview_end = s.find("\n/* ===== PRINT: ऐप में फोन का प्रिंट स्क्रीन", preview_start)
if preview_start < 0 or preview_end < 0:
    raise SystemExit("गड़बड़ी: openInvoicePreview() का पूरा हिस्सा नहीं मिला। index.html नहीं बदली गई।")
preview = s[preview_start:preview_end]
preview = preview.replace("function openInvoicePreview(){", "function openInvoicePreview(gstId){", 1)
old_calc = '''const goods=items.reduce((s,i)=>s+i.p,0);
const taxable=goods+courier;
const cgst=taxable*0.025,sgst=taxable*0.025;
const fmt=v=>{const r=Math.round(v*100)/100;return Number.isInteger(r)?String(r):r.toFixed(2)};
const total=Math.round((taxable+cgst+sgst)*100)/100;'''
new_calc = '''const goods=items.reduce((s,i)=>s+i.p,0);
const packRaw=parseFloat(document.getElementById("packAmt")?document.getElementById("packAmt").value:0);
const packaging=isNaN(packRaw)?0:packRaw;
const taxable=goods;
const gstOption=gstFind(gstId||gstLast());
const gstParts=gstOption.parts.map(p=>({label:p[0],amount:taxable*p[1]/100}));
const fmt=v=>{const r=Math.round(v*100)/100;return Number.isInteger(r)?String(r):r.toFixed(2)};
const gstTotal=gstParts.reduce((sum,p)=>sum+p.amount,0);
const total=Math.round((goods+courier+packaging+gstTotal)*100)/100;
const ex=[];
if(courier)ex.push(["Courier Charges",fmt(courier)]);
if(packaging)ex.push(["Packaging Charges",fmt(packaging)]);
gstParts.forEach(p=>ex.push([p.label,fmt(p.amount)]));'''
if preview.count(old_calc) != 1:
    raise SystemExit("गड़बड़ी: GST calculation block नहीं मिला। index.html नहीं बदली गई।")
preview = preview.replace(old_calc, new_calc, 1)
old_row = '''<tr>
<td style="${L}${R}"></td><td style="${R}"></td><td style="${R}"></td>
<td style="${R}text-align:right;padding:6px;font-weight:bold;white-space:nowrap">Courier Charges<br>CGST 2.5%<br>SGST 2.5%</td><td style="${R}"></td>
<td style="${R}text-align:right;padding:6px;font-weight:bold">${courier?fmt(courier):"&nbsp;"}<br>${fmt(cgst)}<br>${fmt(sgst)}</td>
</tr>'''
new_row = '''${ex.length?`<tr>
<td style="${L}${R}"></td><td style="${R}"></td><td style="${R}"></td>
<td style="${R}text-align:right;padding:6px;font-weight:bold;white-space:nowrap">${ex.map(e=>e[0]).join("<br>")}</td><td style="${R}"></td>
<td style="${R}text-align:right;padding:6px;font-weight:bold">${ex.map(e=>e[1]).join("<br>")}</td>
</tr>`:""}'''
if preview.count(old_row) != 1:
    raise SystemExit("गड़बड़ी: Invoice में Courier/CGST/SGST वाली row नहीं मिली। index.html नहीं बदली गई।")
preview = preview.replace(old_row, new_row, 1)
s = s[:preview_start] + preview + s[preview_end:]

# 7) Reusable GST popup. Cancel opens the ordinary PDF without GST.
gst_block = r'''/* GST_PICKER_PATCH_V2 */
const GST_OPTS=[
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
function gstAsk(onPick,onCancel){
const ok=Array.from(document.querySelectorAll(".table-row")).some(r=>{
const name=r.querySelector(".i-name").value.trim();
const price=parseFloat(r.querySelector(".i-price").value);
return name&&!isNaN(price);
});
if(!ok){alert("कृपया कम से कम 1 आइटम भरें!");if(onCancel)onCancel();return}
const last=gstLast();
let h='<h3 style="margin:0 0 10px">🧾 GST चुनें</h3>';
GST_OPTS.forEach(o=>{
h+='<button type="button" onclick="gstPick(\''+o.id+'\')" style="'+DLG_BTN+';background:'+(o.id===last?"#16a34a":"#2563eb")+';width:100%;margin-bottom:8px">'+o.label+'</button>';
});
h+='<button type="button" onclick="gstCancel()" style="'+DLG_BTN+';background:#64748b;width:100%">रद्द करें — सामान्य PDF</button>';
window._gstPickCallback=onPick||null;
window._gstCancelCallback=onCancel||null;
secDlg(h);
}
function gstPick(id){
try{localStorage.setItem("gst_mode",id)}catch(e){}
const cb=window._gstPickCallback;
window._gstPickCallback=null;window._gstCancelCallback=null;
secClose();
if(cb)cb(id);
}
function gstCancel(){
const cb=window._gstCancelCallback;
window._gstPickCallback=null;window._gstCancelCallback=null;
secClose();
if(cb)cb();
}
document.getElementById("pdfPreviewBtn").addEventListener("click",function(){
gstAsk(function(gstId){openInvoicePreview(gstId)},function(){openInvoicePreview("none")});
});'''
replace_once(
    'document.getElementById("pdfPreviewBtn").addEventListener("click",openInvoicePreview);',
    gst_block,
    "Print/PDF button GST popup"
)

# 8) WhatsApp should not show the GST chooser; it uses the last selected GST mode.
replace_once(
    'pdfHistoryBill(id);\nsetTimeout(()=>{',
    'pdfHistoryBill(id,{skipGst:true});\nsetTimeout(()=>{',
    "WhatsApp direct PDF call"
)

# 9) Validate everything before writing.
required = [
    "GST_PICKER_PATCH_V2",
    "function openInvoicePreview(gstId)",
    "function pdfHistoryBill(id,options)",
    'packaging:parseFloat(document.getElementById("packAmt").value)||0',
    "const taxable=goods;",
    "pdfHistoryBill(id,{skipGst:true})",
    "function gstCancel()"
]
missing = [item for item in required if item not in s]
if missing:
    raise SystemExit("गड़बड़ी: अंतिम जाँच असफल: " + ", ".join(missing) + "। index.html नहीं बदली गई।")

backup = path.with_suffix(path.suffix + ".bak")
if backup.exists():
    backup = path.with_suffix(path.suffix + ".bak2")
shutil.copy2(path, backup)
path.write_text(s, encoding="utf-8")
print("✅ बदलाव सफलतापूर्वक लागू हुए:", path)
print("🛟 पुरानी फाइल का बैकअप:", backup)
print("WhatsApp में GST popup नहीं खुलेगा; वह आखिरी चुना हुआ GST mode इस्तेमाल करेगा।")
