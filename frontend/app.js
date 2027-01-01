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

function priceValue(row,...keys){for(const k of keys){if(row[k]!==undefined&&row[k]!==null&&row[k]!=="")return row[k]}return "—"}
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
\n$('mandiSearch').onclick=async()=>{
 const typedCommodity=$('commodity').value.trim();const aliases={'गेहूँ':'Wheat','गेहू':'Wheat','गेंहू':'Wheat','गेहूं':'Wheat','gehu':'Wheat','gehun':'Wheat','धान':'Paddy(Dhan)(Common)','dhan':'Paddy(Dhan)(Common)','चावल':'Rice','chawal':'Rice','rice':'Rice','मक्का':'Maize','मकई':'Maize','makka':'Maize','बाजरा':'Bajra','bajra':'Bajra','ज्वार':'Jowar','jowar':'Jowar','चना':'Gram','chana':'Gram','सरसों':'Mustard','sarson':'Mustard','प्याज':'Onion','pyaj':'Onion','pyaaj':'Onion','आलू':'Potato','aloo':'Potato','टमाटर':'Tomato','tamatar':'Tomato','लहसुन':'Garlic','lahsun':'Garlic','सोयाबीन':'Soyabean','soyabean':'Soyabean','कपास':'Cotton','kapas':'Cotton','मूंगफली':'Groundnut','moongfali':'Groundnut','अरहर':'Tur/Arhar','arhar':'Tur/Arhar','तुअर':'Tur/Arhar'};const commodity=aliases[typedCommodity.toLowerCase()]||typedCommodity;const state=$('mandiState').value,district=$('mandiDistrict').value,selectedDate=$('mandiDate').value;
 if(!commodity){$('mandiMsg').textContent='पहले फसल का नाम लिखें।';$('mandiResults').innerHTML='';return}
 $('mandiSearch').disabled=true;$('mandiMsg').textContent='सरकारी Agmarknet डेटा खोजा जा रहा है…';$('mandiResults').innerHTML='';
 const qs=new URLSearchParams({commodity,limit:'1000'});if(state)qs.set('state',state);if(district)qs.set('district',district);if(selectedDate)qs.set('date',selectedDate);
 try{
  let d=await api('/api/mandi?'+qs.toString());let rows=Array.isArray(d.data)?d.data:(Array.isArray(d)?d:[]);
  if(!rows.length){$('mandiMsg').textContent='इस फसल की नवीनतम उपलब्ध मंडी रिपोर्ट नहीं मिली।';$('mandiResults').innerHTML='<p class="warning">API में इस फसल का रिकॉर्ड नहीं मिला। कोई अनुमानित भाव नहीं दिखाया गया है। फसल का नाम जाँचें या बाद में फिर कोशिश करें।</p>';return}
  $('mandiMsg').textContent=rows.length+' मंडी रिकॉर्ड मिले।'+(d.search_note?' '+d.search_note:'');
  const cell=v=>esc(String(v??'—'));
  $('mandiResults').innerHTML='<div class="mandi-table-wrap"><table class="mandi-table"><thead><tr><th>राज्य / जिला</th><th>मंडी</th><th>फसल / किस्म</th><th>तारीख</th><th>न्यूनतम ₹/क्विंटल</th><th>अधिकतम ₹/क्विंटल</th><th>मॉडल ₹/क्विंटल</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+cell(priceValue(r,'state'))+'<small>'+cell(priceValue(r,'district'))+'</small></td><td>'+cell(priceValue(r,'market'))+'</td><td>'+cell(priceValue(r,'commodity'))+'<small>'+cell(priceValue(r,'variety'))+'</small></td><td>'+cell(priceValue(r,'arrival_date','date'))+'</td><td>₹'+cell(priceValue(r,'min_price','minPrice'))+'</td><td>₹'+cell(priceValue(r,'max_price','maxPrice'))+'</td><td><b>₹'+cell(priceValue(r,'modal_price','modalPrice'))+'</b></td></tr>').join('')+'</tbody></table></div><small class="mandi-unit">स्रोत: Agmarknet / data.gov.in के माध्यम से India API। ये रिपोर्टेड थोक भाव हैं, खुदरा भाव नहीं।</small>';
 }catch(e){$('mandiMsg').textContent=e.message;$('mandiResults').innerHTML='<p class="warning">अभी असली मंडी डेटा नहीं मिल पाया। कोई अनुमानित कीमत नहीं दिखाई गई है। थोड़ी देर बाद फिर कोशिश करें।</p>'}
 finally{$('mandiSearch').disabled=false}
};
$('commodity').addEventListener('keydown',e=>{if(e.key==='Enter')$('mandiSearch').click()});
