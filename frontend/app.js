const $=id=>document.getElementById(id);let mode='login',token=localStorage.getItem('ks_token')||'',photo=null;
function setMode(m){mode=m;$('loginTab').classList.toggle('active',m==='login');$('registerTab').classList.toggle('active',m==='register');$('nameWrap').classList.toggle('hide',m!=='register');$('heading').textContent=m==='login'?'अपने खाते में लॉगिन करें':'नया किसान खाता बनाएँ';$('sub').textContent=m==='login'?'आगे बढ़ने के लिए पहले लॉगिन करें।':'नाम, ईमेल और पासवर्ड से खाता बनाएँ।';$('submit').textContent=m==='login'?'लॉगिन करें →':'खाता बनाएँ →';$('authMsg').textContent=''}
$('loginTab').onclick=()=>setMode('login');$('registerTab').onclick=()=>setMode('register');
async function api(path,opt={}){opt.headers=opt.headers||{};if(token)opt.headers.Authorization='Bearer '+token;const r=await fetch(path,opt);const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.detail||'सेवा में समस्या हुई');return d}
function enter(user){$('auth').classList.add('hide');$('site').classList.remove('hide');$('user').textContent=user.name;$('welcome').textContent=user.name.split(' ')[0];page('home')}
function exit(){token='';localStorage.removeItem('ks_token');$('site').classList.add('hide');$('auth').classList.remove('hide')}
$('form').onsubmit=async e=>{e.preventDefault();$('submit').disabled=true;$('authMsg').textContent='कृपया प्रतीक्षा करें…';let body={email:$('email').value.trim(),password:$('password').value};if(mode==='register')body.name=$('name').value.trim();try{const d=await api(mode==='login'?'/api/login':'/api/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});token=d.token;localStorage.setItem('ks_token',token);enter(d.user)}catch(err){$('authMsg').textContent=err.message}finally{$('submit').disabled=false}};
$('logout').onclick=exit;
function page(p){document.querySelectorAll('.page').forEach(x=>x.classList.add('hide'));$(p).classList.remove('hide');if(p==='history')loadReports();window.scrollTo(0,0)}
document.querySelectorAll('[data-page]').forEach(b=>b.addEventListener('click',()=>page(b.dataset.page)));
$('photo').onchange=()=>{photo=$('photo').files[0]||null;$('check').disabled=!photo;$('result').textContent='';if(photo){$('preview').src=URL.createObjectURL(photo);$('preview').classList.remove('hide')}else $('preview').classList.add('hide')};
$('check').onclick=async()=>{if(!photo)return;$('check').disabled=true;$('check').textContent='जाँच चल रही है…';$('diagnoseMsg').textContent='फोटो सर्वर पर भेजी गई है। पहली जाँच में AI मॉडल लोड होने के कारण 1–3 मिनट लग सकते हैं।';$('result').textContent='कृपया पेज बंद न करें…';let f=new FormData();f.append('image',photo);const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),180000);try{let d=await api('/api/diagnose',{method:'POST',body:f,signal:controller.signal});$('result').innerHTML='<h2>'+esc(d.label)+'</h2><p><b>AI मॉडल स्कोर: '+d.model_score+'% (यह सही होने की गारंटी नहीं है)</b></p><p>'+esc(d.advice)+'</p><p class="warning">'+esc(d.note||'AI परिणाम केवल शुरुआती संकेत है। उपचार से पहले विशेषज्ञ से पुष्टि करें।')+'</p>'+(d.top_predictions?'<h3>अन्य संभावित पहचान</h3><ul>'+d.top_predictions.map(p=>'<li>'+esc(p.label)+' — '+p.confidence+'%</li>').join('')+'</ul>':'');$('diagnoseMsg').textContent='रिपोर्ट आपके खाते में सेव हो गई।'}catch(e){$('result').textContent='';$('diagnoseMsg').textContent=e.name==='AbortError'?'जाँच में 3 मिनट से अधिक समय लगा। सर्वर पर AI मॉडल लोड नहीं हो पाया हो सकता है। दोबारा कोशिश करें या सर्वर लॉग जाँचें।':e.message}finally{clearTimeout(timeout);$('check').disabled=false;$('check').textContent='AI से जाँच करें'}};
function esc(s){return String(s).replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]))}
async function loadReports(){const box=$('reports');box.textContent='लोड हो रहा है…';try{let rows=await api('/api/history');if(!rows.length){box.textContent='अभी कोई रिपोर्ट नहीं है।';return}box.innerHTML=rows.map(r=>'<div class="report"><div><b>'+esc(r.label)+'</b><small>'+new Date(r.created_at).toLocaleString('hi-IN')+' · '+r.confidence+'%</small></div><button class="delete" data-id="'+r.id+'">हटाएँ</button></div>').join('');box.querySelectorAll('[data-id]').forEach(b=>b.onclick=async()=>{if(confirm('यह रिपोर्ट हटाएँ?')){await api('/api/history/'+b.dataset.id,{method:'DELETE'});loadReports()}})}catch(e){box.textContent=e.message}}
(async()=>{if(!token)return;try{enter(await api('/api/me'))}catch(e){exit()}})();

let confirmedMandiDate='';
$('mandiDate').addEventListener('change',()=>{confirmedMandiDate='';$('mandiDateMsg').textContent='नई तारीख चुनी गई है। लागू करने के लिए तारीख OK करें।'});
$('mandiDateApply').onclick=()=>{confirmedMandiDate=$('mandiDate').value;$('mandiDateMsg').textContent=confirmedMandiDate?'चुनी गई तारीख '+confirmedMandiDate+' लागू हो गई। अब मंडी भाव खोजें।':'कोई तारीख नहीं चुनी गई। खोज में नवीनतम उपलब्ध रिपोर्ट आएगी।'};
function priceValue(row,...keys){for(const k of keys){if(row[k]!==undefined&&row[k]!==null&&row[k]!=="")return row[k]}return "—"}
function mandiDateInfo(value){
 if(value===undefined||value===null||value==='')return null;
 const s=String(value).trim();
 let m=s.match(/^(\\d{4})[-/](\\d{1,2})[-/](\\d{1,2})/);
 if(m)return {iso:m[1]+'-'+m[2].padStart(2,'0')+'-'+m[3].padStart(2,'0'),display:m[3].padStart(2,'0')+'/'+m[2].padStart(2,'0')+'/'+m[1]};
 m=s.match(/^(\\d{1,2})[-/](\\d{1,2})[-/](\\d{4})/);
 if(m)return {iso:m[3]+'-'+m[2].padStart(2,'0')+'-'+m[1].padStart(2,'0'),display:m[1].padStart(2,'0')+'/'+m[2].padStart(2,'0')+'/'+m[3]};
 return null;
}
function mandiTodayIso(){
 const p=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
 const v=Object.fromEntries(p.map(x=>[x.type,x.value]));
 return v.year+'-'+v.month+'-'+v.day;
}
// Load the complete India state/district list locally; no extra API key is needed.
(async()=>{
 try{
  const response=await fetch('/india-states-districts.json');
  if(!response.ok)throw Error('स्थान सूची लोड नहीं हुई');
  const places=await response.json();
  places.sort((a,b)=>a.name.localeCompare(b.name,'en'));
  places.forEach(item=>{const opt=document.createElement('option');opt.value=item.name;opt.textContent=item.name;$('mandiState').appendChild(opt)});
  $('mandiState').addEventListener('change',()=>{
   const selected=places.find(x=>x.name===$('mandiState').value);
   const district=$('mandiDistrict');
   district.innerHTML='<option value="">सभी जिले</option>';
   if(selected){selected.districts.slice().sort((a,b)=>a.name.localeCompare(b.name,'en')).forEach(item=>{const opt=document.createElement('option');opt.value=item.name;opt.textContent=item.name;district.appendChild(opt)});district.disabled=false}
   else{district.innerHTML='<option value="">पहले राज्य चुनें</option>';district.disabled=true}
  });
 }catch(e){$('mandiMsg').textContent='राज्य/जिला सूची लोड नहीं हुई। पेज रीफ्रेश करें।'}
})();

$('mandiSearch').onclick=async()=>{
 const typedCommodity=$('commodity').value.trim();const aliases={'गेहूँ':'Wheat','गेहू':'Wheat','गेंहू':'Wheat','गेहूं':'Wheat','gehu':'Wheat','gehun':'Wheat','धान':'Paddy(Common)','dhan':'Paddy(Common)','चावल':'Rice','chawal':'Rice','rice':'Rice','मक्का':'Maize','मकई':'Maize','makka':'Maize','बाजरा':'Bajra','bajra':'Bajra','ज्वार':'Jowar','jowar':'Jowar','चना':'Gram','chana':'Gram','सरसों':'Mustard','sarson':'Mustard','प्याज':'Onion','pyaj':'Onion','pyaaj':'Onion','आलू':'Potato','aloo':'Potato','टमाटर':'Tomato','tamatar':'Tomato','लहसुन':'Garlic','lahsun':'Garlic','सोयाबीन':'Soyabean','soyabean':'Soyabean','कपास':'Cotton','kapas':'Cotton','मूंगफली':'Groundnut','moongfali':'Groundnut','अरहर':'Tur/Arhar','arhar':'Tur/Arhar','तुअर':'Tur/Arhar'};const commodity=aliases[typedCommodity.toLowerCase()]||typedCommodity;const state=$('mandiState').value,district=$('mandiDistrict').value,selectedDate=$('mandiDate').value;
 if(selectedDate && confirmedMandiDate!==selectedDate){$('mandiMsg').textContent='पहले चुनी हुई तारीख के सामने तारीख OK करें।';$('mandiResults').innerHTML='';return;}
 if(!commodity){$('mandiMsg').textContent='पहले फसल का नाम लिखें।';$('mandiResults').innerHTML='';return}
 $('mandiSearch').disabled=true;$('mandiMsg').textContent='सरकारी Agmarknet डेटा खोजा जा रहा है…';$('mandiResults').innerHTML='';
 const qs=new URLSearchParams({commodity,limit:'1000'});if(state)qs.set('state',state);if(district)qs.set('district',district);if(selectedDate)qs.set('date',selectedDate);
 try{
  let d=await api('/api/mandi?'+qs.toString());let rows=Array.isArray(d.data)?d.data:(Array.isArray(d)?d:[]);
  if(!rows.length){$('mandiMsg').textContent='इस फसल की नवीनतम उपलब्ध मंडी रिपोर्ट नहीं मिली।';$('mandiResults').innerHTML='<p class="warning">API में इस फसल का रिकॉर्ड नहीं मिला। कोई अनुमानित भाव नहीं दिखाया गया है। फसल का नाम जाँचें या बाद में फिर कोशिश करें।</p>';return}
  $('mandiMsg').textContent=rows.length+' मंडी रिकॉर्ड मिले।'+(d.search_note?' '+d.search_note:'');
  const cell=v=>esc(String(v??'—'));
  const datedRows=rows.map(r=>({row:r,info:mandiDateInfo(priceValue(r,'arrival_date','date','report_date'))}));
  const uniqueDates=[...new Map(datedRows.filter(x=>x.info).map(x=>[x.info.iso,x.info])).values()].sort((a,b)=>b.iso.localeCompare(a.iso));
  const responseDate=mandiDateInfo(d.report_date);
  if(!uniqueDates.length&&responseDate)uniqueDates.push(responseDate);
  const todayIso=mandiTodayIso();
  let dateHeading='रिपोर्ट की तारीख उपलब्ध नहीं';
  if(uniqueDates.length===1){
   const info=uniqueDates[0];
   dateHeading=(info.iso===todayIso?'🟢 आज का भाव':'🕘 पुरानी उपलब्ध रिपोर्ट')+' — '+info.display;
  }else if(uniqueDates.length>1){
   dateHeading='अलग-अलग तारीखों की रिपोर्ट: '+uniqueDates.map(x=>x.display+(x.iso===todayIso?' (आज)':'')).join(', ');
  }
  const dateBanner='<div class="panel" style="margin:12px 0;padding:12px 16px"><b>'+dateHeading+'</b><small style="display:block;margin-top:5px">हर मंडी के सामने उसकी अपनी रिपोर्ट की तारीख दी गई है। आज की तारीख न होने पर पुरानी रिपोर्ट को आज का भाव नहीं माना जाएगा।</small></div>';
  $('mandiResults').innerHTML=dateBanner+'<div class="mandi-table-wrap"><table class="mandi-table"><thead><tr><th>राज्य / जिला</th><th>मंडी</th><th>फसल / किस्म</th><th>रिपोर्ट की तारीख</th><th>न्यूनतम ₹/क्विंटल</th><th>अधिकतम ₹/क्विंटल</th><th>मॉडल ₹/क्विंटल</th></tr></thead><tbody>'+datedRows.map(({row:r,info})=>{const dateText=info?info.display:'तारीख उपलब्ध नहीं';const dateTag=info?(info.iso===todayIso?'आज की रिपोर्ट':'पुरानी रिपोर्ट'):'';return '<tr><td>'+cell(priceValue(r,'state'))+'<small>'+cell(priceValue(r,'district'))+'</small></td><td>'+cell(priceValue(r,'market'))+'</td><td>'+cell(priceValue(r,'commodity'))+'<small>'+cell(priceValue(r,'variety'))+'</small></td><td><b>'+dateText+'</b><small>'+dateTag+'</small></td><td>₹'+cell(priceValue(r,'min_price','minPrice'))+'</td><td>₹'+cell(priceValue(r,'max_price','maxPrice'))+'</td><td><b>₹'+cell(priceValue(r,'modal_price','modalPrice'))+'</b></td></tr>'}).join('')+'</tbody></table></div><small class="mandi-unit">स्रोत: Agmarknet / data.gov.in के माध्यम से India API। ये रिपोर्टेड थोक भाव हैं, खुदरा भाव नहीं।</small>';
 }catch(e){$('mandiMsg').textContent=e.message;$('mandiResults').innerHTML='<p class="warning">अभी असली मंडी डेटा नहीं मिल पाया। कोई अनुमानित कीमत नहीं दिखाई गई है। थोड़ी देर बाद फिर कोशिश करें।</p>'}
 finally{$('mandiSearch').disabled=false}
};
$('commodity').addEventListener('keydown',e=>{if(e.key==='Enter')$('mandiSearch').click()});

// Weather page: uses browser location and the free Open-Meteo forecast endpoint.
$('loadWeather').onclick=()=>{
 const msg=$('weatherMsg'),out=$('weatherResult');msg.textContent='आपकी लोकेशन और मौसम जानकारी प्राप्त की जा रही है…';out.innerHTML='';
 if(!navigator.geolocation){msg.textContent='इस ब्राउज़र में लोकेशन उपलब्ध नहीं है।';return}
 navigator.geolocation.getCurrentPosition(async pos=>{
  try{
   const {latitude,longitude}=pos.coords;
   const url='https://api.open-meteo.com/v1/forecast?latitude='+latitude+'&longitude='+longitude+'&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,wind_speed_10m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=3&timezone=auto';
   const res=await fetch(url);if(!res.ok)throw Error('मौसम सेवा से जवाब नहीं मिला');const d=await res.json();const c=d.current,labels={0:'साफ आसमान',1:'मुख्यतः साफ',2:'आंशिक बादल',3:'बादल',45:'कोहरा',48:'कोहरा',51:'हल्की बूंदाबांदी',53:'बूंदाबांदी',55:'तेज बूंदाबांदी',61:'हल्की बारिश',63:'बारिश',65:'तेज बारिश',71:'हल्की बर्फबारी',80:'बारिश की बौछार',81:'तेज बौछार',95:'गरज-चमक के साथ बारिश'};
   out.innerHTML='<h2>'+esc(labels[c.weather_code]||'मौसम की स्थिति')+'</h2><p><b style="font-size:2rem">'+Math.round(c.temperature_2m)+'°C</b> · महसूस '+Math.round(c.apparent_temperature)+'°C</p><p>नमी: '+c.relative_humidity_2m+'% · हवा: '+c.wind_speed_10m+' km/h · बारिश: '+c.precipitation+' mm</p><h3>अगले 3 दिन</h3><div class="weather-days">'+d.daily.time.map((day,i)=>'<div class="panel"><b>'+new Date(day+'T00:00:00').toLocaleDateString('hi-IN',{weekday:'short',day:'numeric',month:'short'})+'</b><p>'+d.daily.temperature_2m_min[i]+'° से '+d.daily.temperature_2m_max[i]+'°C</p><small>बारिश की संभावना: '+d.daily.precipitation_probability_max[i]+'%</small></div>').join('')+'</div><small>स्रोत: Open-Meteo · मौसम पूर्वानुमान बदल सकता है।</small>';
   msg.textContent='आपके फोन की लोकेशन के अनुसार मौसम मिला।';
  }catch(e){msg.textContent=e.message}
 },()=>{msg.textContent='लोकेशन की अनुमति नहीं मिली। फोन की Location चालू करके अनुमति दें।'},{enableHighAccuracy:false,timeout:15000});
};
const cropGuides={
 'गेहूँ':['बुवाई: सामान्यतः रबी मौसम, स्थानीय किस्म और जिले के अनुसार समय चुनें।','देखभाल: खेत में उचित नमी रखें, खरपतवार और पीले रतुआ जैसे रोगों की निगरानी करें।','सलाह: प्रमाणित बीज और मिट्टी जाँच के आधार पर खाद दें।'],
 'धान':['बुवाई/रोपाई: मानसून और स्थानीय सिंचाई सुविधा के अनुसार।','देखभाल: खेत में जरूरत के अनुसार पानी रखें और तना छेदक/झुलसा रोग की निगरानी करें।','सलाह: संतुलित खाद दें और पानी की बचत वाली विधियाँ अपनाएँ।'],
 'आलू':['बुवाई: आमतौर पर ठंडे मौसम में; क्षेत्र के अनुसार समय बदलता है।','देखभाल: जल निकासी अच्छी रखें और पछेती झुलसा रोग पर नजर रखें।','सलाह: स्वस्थ बीज आलू और मिट्टी चढ़ाने की सही विधि अपनाएँ।'],
 'टमाटर':['बुवाई: मौसम और क्षेत्र के अनुसार नर्सरी तैयार करें।','देखभाल: सहारा दें, जल निकासी रखें और पत्ती मोड़क/झुलसा रोग देखें।','सलाह: फल छेदक की निगरानी और संतुलित सिंचाई करें।'],
 'मक्का':['बुवाई: खरीफ, रबी या जायद मौसम स्थानीय क्षेत्र के अनुसार।','देखभाल: शुरुआती अवस्था में खरपतवार नियंत्रण और जल निकासी जरूरी है।','सलाह: फॉल आर्मीवर्म के लक्षण दिखें तो कृषि विशेषज्ञ से सलाह लें।'],
 'सरसों':['बुवाई: सामान्यतः रबी मौसम में स्थानीय अनुशंसा के अनुसार।','देखभाल: माहू कीट और सफेद रतुआ की निगरानी करें।','सलाह: समय पर सिंचाई और संतुलित पोषण रखें।']
};
function showCropInfo(){const q=$('cropSearch').value.trim().toLowerCase();const key=Object.keys(cropGuides).find(k=>k.toLowerCase()===q);$('cropInfo').innerHTML=key?'<h2>'+key+'</h2><ul>'+cropGuides[key].map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'<p>उपलब्ध गाइड: गेहूँ, धान, आलू, टमाटर, मक्का और सरसों। इनमें से किसी फसल का नाम लिखें।</p>'}
$('cropSearch').addEventListener('input',showCropInfo);
