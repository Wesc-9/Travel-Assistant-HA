/* Native Lovelace custom card; no external dependencies. */
const money = n => Number.isFinite(n) ? new Intl.NumberFormat("nb-NO",{style:"currency",currency:"NOK",maximumFractionDigits:0}).format(n) : "–";
const safeUrl = value => { try { const u = new URL(value); return u.protocol === "https:" && !u.username && !u.password ? u.href : null; } catch { return null; } };
const node = (tag, text, cls) => { const el=document.createElement(tag); if(text!==undefined)el.textContent=text; if(cls)el.className=cls; return el; };
const bagLabel=o=>{const b=o.bag_info||{};return b.status==="included"?"Bagasje medregnet: "+b.checked_bags+" innsjekket · "+b.carryon_bags+" håndbagasje · "+money(b.fee_amount)+" av prisen. Legg til samme bagasje ved bestilling.":b.status==="without_checked_bag"?"Uten innsjekket bagasje – tillegg må sjekkes":b.status==="not_included"?"Bagasje ikke medregnet – sjekk tillegg":b.status==="not_applicable"?"Kun hotell":"Bagasje ikke bekreftet – sjekk arrangør";};
const marketNames={no:"Norge",se:"Sverige",dk:"Danmark",fi:"Finland",de:"Tyskland",uk:"Storbritannia",nl:"Nederland",fr:"Frankrike",es:"Spania",it:"Italia",pl:"Polen",us:"USA",ae:"Emiratene"};
const showMarkets=(body,o)=>{
  if(!o.sales_market)return;
  body.append(node("div","Salgsmarked: "+(marketNames[o.sales_market]||o.sales_market)+" · NOK","muted"));
  if(o.original_currency)body.append(node("div","Originalpris: "+o.original_price.toLocaleString("nb-NO")+" "+o.original_currency+" · NOK omregnet med ECB-kurs "+o.fx_date+". Reise til avreiseflyplassen og valutapåslag kommer eventuelt i tillegg.","muted"));
  if(o.market_prices?.length>1){
    const box=node("div",undefined,"muted");box.append(node("strong","Observerte priser for samme hotell og datoer"));
    for(const item of o.market_prices)box.append(node("div",(marketNames[item.market]||item.market)+" · "+money(item.price)));
    box.append(node("div","Rom, leverandør og vilkår kan variere. Ikke bekreftet identisk tilbud."));body.append(box);
  }
};
const states = {waiting:"Venter på neste søk",climate_reconfigure:"Endre klimafilter – kun Restplass støttes",partial:"Delvis søk – noen ruter gjenstår",deferred:"Utsatt – API-grense eller ventetid",ok:"Oppdatert",paused:"Pauset",expired:"Utløpt",api_error:"API-feil",unavailable:"Utilgjengelig",unknown:"Ukjent"};
const watchConfigs=hass=>{
  const groups=new Map(), roles={lowest_price:"entity",budget:"budget_entity",favorites:"favorites_entity",search_status:"status_entity",search_now:"refresh_entity"};
  for(const [id,state] of Object.entries(hass?.states||{})){
    const a=state.attributes||{}, field=roles[a.travel_role]||(a.travel_role==="matches"?"matches_entity":null);
    if(!field||!a.travel_entry_id)continue;
    const c=groups.get(a.travel_entry_id)||{type:"custom:travel-assistant-card",title:a.travel_name||"Reisesøk"};
    c[field]=id;groups.set(a.travel_entry_id,c);
  }
  return [...groups.values()].filter(c=>Object.values(roles).every(k=>c[k])).sort((a,b)=>a.title.localeCompare(b.title,"nb"));
};
class TravelAssistantEditor extends HTMLElement {
  setConfig(config){this.config={...config};this.render();}
  set hass(hass){this._hass=hass;this.render();}
  render(){
    if(!this.config||!this._hass)return;
    const configs=watchConfigs(this._hass), select=node("select"), placeholder=node("option","Velg reisesøk");placeholder.value="";select.append(placeholder);
    for(const c of configs){const opt=node("option",c.title);opt.value=c.entity;select.append(opt);}
    select.value=configs.some(c=>c.entity===this.config.entity)?this.config.entity:"";
    select.onchange=()=>{const c=configs.find(c=>c.entity===select.value);if(c){this.config={...this.config,...c};this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this.config},bubbles:true,composed:true}));}};
    this.replaceChildren(node("p","Velg et reisesøk. Sensorer og søkeknapp kobles automatisk."),select);
    if(!configs.length)this.append(node("p","Ingen komplette Travel Assistant-søk funnet. Legg til integrasjonen og aktiver sensorene først."));
  }
}
class TravelAssistantCard extends HTMLElement {
  static getConfigElement(){return document.createElement("travel-assistant-editor");}
  static getStubConfig(hass){return watchConfigs(hass)[0]||{type:"custom:travel-assistant-card"};}
  setConfig(config) {
    // The editor can start with an empty configuration.
    this.config=config;
    this.render();
  }
  set hass(hass) {
    this._hass=hass;
    if (!this.config) return;
    const signature=JSON.stringify([this.config.entity,this.config.budget_entity,this.config.favorites_entity,this.config.status_entity,this.config.refresh_entity].map(id=>hass.states[id]||null));
    if(signature!==this.signature){this.signature=signature;this.render();}
  }
  getCardSize(){return 7;}
  async action(domain,service,data){
    if(this.busy)return;
    this.busy=true;this.error="";this.render();
    try{await this._hass.callService(domain,service,data);}
    catch(e){this.error=e?.message||"Handlingen kunne ikke utføres.";}
    finally{this.busy=false;this.render();}
  }
  async openArchive(){
    this.archiveView={loading:true};this.render();
    try{
      const r=await this._hass.callWS({type:"call_service",domain:"travel_assistant",service:"get_archive_settings",service_data:{},return_response:true});
      if(this.archiveView)this.archiveView={original:r.response,draft:{...r.response},confirm:false};
    }catch(e){if(this.archiveView)this.archiveView={error:e?.message||"Innstillinger kunne ikke hentes."};}
    this.render();
  }
  archivePanel(){
    const view=this.archiveView,panel=node("div",undefined,"stat"),header=node("div",undefined,"top"),close=node("button","Lukk");
    close.onclick=()=>{this.archiveView=null;this.render();};header.append(node("strong","Felles prisarkiv"),close);panel.append(header);
    if(view.loading||!view.draft){panel.append(node("div",view.error||"Henter lagringsinnstillinger…","muted"));return panel;}
    const fields=[["detail_days","Detaljert historikk (dager)",1,30],["daily_days","Dagspriser (dager)",30,730],["favorite_daily_days","Dagspriser for favoritter",30,1825],["retention_days","Total historikk (dager)",90,1825],["max_mb","Maks hoveddatabase (MB)",64,4096]];
    panel.append(node("div","Brukt plass: "+(Number(view.original.database_bytes||0)/1048576).toFixed(1)+" MB · Gjelder alle søk.","muted"));
    for(const [key,label,min,max] of fields){
      const row=node("label",undefined,"setting-row"),input=node("input");row.append(node("span",label));
      input.type="number";input.min=String(min);input.max=String(max);input.step="1";input.value=String(view.draft[key]);input.oninput=()=>{view.draft[key]=input.value;};row.append(input);panel.append(row);
    }
    const confirm=node("label",undefined,"setting-row"),check=node("input");check.type="checkbox";check.checked=view.confirm;check.onchange=()=>{view.confirm=check.checked;};confirm.append(check,node("span","Jeg bekrefter eventuell permanent sletting eller komprimering ved kortere oppbevaring."));panel.append(confirm);
    const save=node("button",view.saving?"Lagrer…":"Lagre arkivinnstillinger");save.disabled=!!view.saving;
    save.onclick=async()=>{
      const values={};for(const [key,,min,max] of fields){const n=Number(view.draft[key]);if(!Number.isSafeInteger(n)||n<min||n>max){view.error="Kontroller alle lagringsgrenser.";this.render();return;}values[key]=n;}
      if(!(values.detail_days<=values.daily_days&&values.daily_days<=values.favorite_daily_days&&values.favorite_daily_days<=values.retention_days)){view.error="Detaljert ≤ daglig ≤ favoritt ≤ total oppbevaring.";this.render();return;}
      if(fields.some(([key])=>key!=="max_mb"&&values[key]<view.original[key])&&!view.confirm){view.error="Bekreft kortere oppbevaring før du lagrer.";this.render();return;}
      view.saving=true;view.error="";this.render();
      try{const r=await this._hass.callWS({type:"call_service",domain:"travel_assistant",service:"set_archive_settings",service_data:{...values,confirm_shorter_retention:view.confirm},return_response:true});if(this.archiveView===view)this.archiveView={original:r.response,draft:{...r.response},confirm:false,saved:true};}
      catch(e){view.error=e?.message||"Innstillingene kunne ikke lagres.";}
      finally{view.saving=false;this.render();}
    };panel.append(save);
    if(view.saved)panel.append(node("div","Lagret. Oppbevaringsreglene brukes ved neste arkivering.","positive"));
    if(view.error)panel.append(node("div",view.error,"error"));
    return panel;
  }
  async exportHistory(view){
    try{
      const r=await this._hass.callWS({type:"call_service",domain:"travel_assistant",service:"get_price_history",service_data:{entity_id:this.config.entity,key:view.key,days:view.days,csv:true,favorite:!!view.favorite},return_response:true});
      if(typeof r.response?.csv!=="string")throw Error("Ingen CSV-data mottatt.");
      const url=URL.createObjectURL(new Blob([r.response.csv],{type:"text/csv;charset=utf-8"}));
      const a=node("a");a.href=url;a.download="travel-assistant-"+view.days+"-dager.csv";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }catch(e){this.error=e?.message||"CSV kunne ikke eksporteres.";this.render();}
  }
  async openHistory(key,label,days=30,favorite=false){
    const request=(this.historyRequest||0)+1;this.historyRequest=request;
    this.historyView={key,label,days,favorite,loading:true};this.render();
    try {
      const result=await this._hass.callWS({type:"call_service",domain:"travel_assistant",service:"get_price_history",service_data:{entity_id:this.config.entity,key,days,favorite},return_response:true});
      if(this.historyRequest===request)this.historyView={key,label,days,favorite,data:result.response};
    } catch(e) {
      if(this.historyRequest===request)this.historyView={key,label,days,favorite,error:e?.message||"Historikken kunne ikke hentes."};
    }
    this.render();
  }
  historyPanel(){
    const view=this.historyView, panel=node("div",undefined,"stat");
    const heading=node("div",undefined,"top"), close=node("button","Lukk");
    close.onclick=()=>{this.historyRequest=(this.historyRequest||0)+1;this.historyView=null;this.render();};
    heading.append(node("strong",view.label),close);panel.append(heading);
    const periods=node("div",undefined,"tabs");
    for(const days of [7,30,90,180,365,1825]){const b=node("button",days===1825?"5 år":days+" d",view.days===days?"selected":"");b.onclick=()=>this.openHistory(view.key,view.label,days,view.favorite);periods.append(b);}
    panel.append(periods);
    if(view.loading||view.error){panel.append(node("div",view.error||"Henter historikk…","muted"));return panel;}
    const d=view.data||{}, weekly=Array.isArray(d.weekly_points)?d.weekly_points:[], pts=[...weekly,...(Array.isArray(d.points)?d.points:[])].filter(p=>Array.isArray(p)&&Number.isFinite(p[1])).sort((a,b)=>a[0].localeCompare(b[0]));
    if(!pts.length){panel.append(node("div","Ingen observerte priser i perioden ennå.","muted"));return panel;}
    panel.append(node("div", "Laveste "+money(d.lowest)+" · Median "+money(d.median)+" · Høyeste "+money(d.highest),"muted"));
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 320 130");svg.setAttribute("width","100%");svg.setAttribute("role","img");svg.setAttribute("aria-label","Observerte laveste dagspriser");
    const end=Date.now(), start=end-(view.days-1)*86400000, chartHigh=Math.max(...pts.map(p=>p[1]),Number.isFinite(d.highest)?d.highest:0), range=Math.max(1,chartHigh-d.lowest);
    let previous=null;
    for(const [day,price] of pts){
      const stamp=Date.parse(day+"T12:00:00Z"),x=Math.max(8,Math.min(312,8+304*(stamp-start)/Math.max(86400000,end-start))),y=112-94*(price-d.lowest)/range;
      if(previous&&Math.round((stamp-previous.stamp)/86400000)===1){const line=document.createElementNS(svg.namespaceURI,"line");for(const [k,v] of Object.entries({x1:previous.x,y1:previous.y,x2:x,y2:y,stroke:"var(--primary-color)","stroke-width":2}))line.setAttribute(k,v);svg.append(line);}
      const dot=document.createElementNS(svg.namespaceURI,"circle");for(const [k,v] of Object.entries({cx:x,cy:y,r:2.4,fill:"var(--primary-color)"}))dot.setAttribute(k,v);const title=document.createElementNS(svg.namespaceURI,"title");title.textContent=day+" · "+money(price);dot.append(title);svg.append(dot);previous={x,y,stamp};
    }
    if(view.days===7&&Array.isArray(d.intraday)&&d.intraday.length){const detail=node("details");detail.append(node("summary","Prisendringer siste 7 dager ("+d.intraday.length+")"));for(const [at,price] of d.intraday.slice(-100).reverse())detail.append(node("div",new Date(at).toLocaleString("nb-NO")+" · "+money(price),"muted"));panel.append(detail);}
    const csvButton=node("button","Eksporter CSV");csvButton.onclick=()=>this.exportHistory(view);panel.append(csvButton);
    panel.append(svg,node("div",d.days_observed+" observerte dager · "+(d.weeks_observed||0)+" uker med eldre ukesdata","muted"),node("div","Kun observerte priser. Eldre uker viser ukens laveste pris. Manglende dager fylles ikke inn.","muted"),node("div","Prisrekord: "+money(d.all_time_low)+" · Database: "+(Number.isFinite(d.database_bytes)?(d.database_bytes/1048576).toFixed(1)+" MB":"–"),"muted"));
    return panel;
  }
  render(){
    if(!this.config||!this._hass)return;
    if(!this.shadowRoot)this.attachShadow({mode:"open"});
    const root=this.shadowRoot, c=this.config, h=this._hass;
    if(!c.entity||!c.budget_entity||!c.favorites_entity||!c.status_entity||!c.refresh_entity){const empty=node("ha-card");empty.append(node("p","Velg et reisesøk i kortets innstillinger."));root.replaceChildren(empty);return;}
    const price=h.states[c.entity], budget=h.states[c.budget_entity], fav=h.states[c.favorites_entity], status=h.states[c.status_entity];
    const good=["ok","partial"].includes(status?.state) && price && !["unavailable","unknown"].includes(price.state);
    const offers=["ok","partial"].includes(status?.state) && Array.isArray(price?.attributes?.offers)?price.attributes.offers:[];
    const hotels=Array.isArray(fav?.attributes.hotels)?fav.attributes.hotels:[];
    const max=budget && !["unknown","unavailable"].includes(budget.state)?Number(budget.state):NaN;
    const card=node("ha-card");
    const css=node("style",`
      :host{display:block} ha-card{overflow:hidden;color:var(--primary-text-color);background:var(--ha-card-background,var(--card-background-color));}
      .wrap{padding:20px} .eyebrow{font-size:11px;letter-spacing:1.5px;text-transform:uppercase;color:var(--secondary-text-color)}
      h2{margin:5px 0 12px;font-size:24px;font-weight:650} .top,.row,.tabs,.actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
      .top{justify-content:space-between} .stats{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:16px 0}
      .stat{border:1px solid var(--divider-color);border-radius:14px;padding:12px;min-width:0} .number{font-size:23px;font-weight:650;margin-top:5px}
      .muted{color:var(--secondary-text-color);font-size:12px;line-height:1.5}
      button,a.link{font:inherit;color:var(--primary-text-color);background:transparent;border:1px solid var(--divider-color);border-radius:10px;padding:9px 12px;cursor:pointer;text-decoration:none}
      button:disabled{opacity:.55;cursor:wait} button.selected{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}
      .tabs{margin:16px 0}.list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px}
      article{border:1px solid var(--divider-color);border-radius:15px;overflow:hidden;min-width:0}
      img{width:100%;height:140px;object-fit:cover;display:block}.body{padding:12px;overflow-wrap:anywhere}
      .hotel{font-size:16px;font-weight:650;margin:0 0 4px}.price{font-size:21px;font-weight:650;margin:10px 0 4px}
      .positive{color:var(--success-color,#268348)} .actions{margin-top:12px;justify-content:space-between}.empty{padding:14px 0;color:var(--secondary-text-color)}
      .setting-row{display:flex;justify-content:space-between;align-items:center;gap:10px;margin:9px 0;flex-wrap:wrap} input[type=number]{max-width:100px;padding:6px;color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:6px} .error{color:var(--error-color);margin:8px 0} a.settings{color:var(--primary-color);font-size:13px}
    `);
    const wrap=node("div",undefined,"wrap"), top=node("div",undefined,"top"), title=node("div");
    title.append(node("div","TRAVEL ASSISTANT · "+(price?.attributes.source||"REISESØK"),"eyebrow"),node("h2",c.title||status?.attributes.travel_name||price?.attributes.travel_name||"Reisevarsel"));top.append(title);
    const refresh=node("button",this.busy?"Arbeider…":"Søk nå");refresh.disabled=!!this.busy||!h.states[c.refresh_entity];refresh.onclick=()=>this.action("button","press",{entity_id:c.refresh_entity});top.append(refresh);wrap.append(top);
    if(h.user?.is_admin){
      const nav=node("div",undefined,"actions");
      const add=node("a","+ Nytt reisevarsel","settings");
      add.href="https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant";
      add.target="_blank";add.rel="noopener noreferrer";
      const manage=node("a","Administrer alle varsler","settings");
      manage.href="/config/integrations/integration/travel_assistant";
      nav.append(add,manage);wrap.append(nav);
    }
    wrap.append(node("div",states[status?.state]||"Ukjent status","muted"));
    const diag=status?.attributes||{};
    if(budget?.attributes.budget_mode==="per_person")wrap.append(node("div","Budsjett: "+money(budget.attributes.configured_budget)+" × "+budget.attributes.budget_persons+" personer = "+money(max)+" (reisende: "+budget.attributes.party_count+")","muted"));
    if(diag.markets_requested?.length)wrap.append(node("div","Salgsmarkeder kontrollert: "+(diag.markets_completed||[]).map(m=>marketNames[m]||m).join(", ")+" · "+(diag.markets_completed||[]).length+" av "+diag.markets_requested.length,"muted"));
    wrap.append(node("div",diag.schedule_mode==="manual"?"Kun manuelle søk":diag.schedule_mode==="fixed"?"Søkes kl. "+(diag.search_times||[]).join(", ")+" (lokal tid)":"Søkeintervall: "+(diag.effective_interval??"–")+" min","muted"));
    if(diag.watch_mode==="market")wrap.append(node("div","Daglig markedsovervåking · ingen prisvarsler","muted"));
    if(diag.hybrid){wrap.append(node("div","Hele Norge: "+diag.broad_completed+" / "+diag.broad_total+" brede søk · prioriterte: "+diag.priority_completed+" / "+diag.priority_total+" · detalj: "+diag.detail_completed+" / "+diag.detail_total+" i denne kjøringen","muted"));wrap.append(node("div","Søkehistorikken viser bredt Norge-søk; enkeltpriser inkluderer roterende detaljsøk.","muted"));}
    else if(Number.isFinite(diag.routes_total))wrap.append(node("div",(diag.routes_completed||0)+" av "+diag.routes_total+" søkeforespørsler kontrollert","muted"));
    if(diag.climate_unverified>0)wrap.append(node("div",diag.climate_unverified+" treff mangler kontrollert klimagrunnlag i denne kjøringen og er utelatt.","muted"));
    if(diag.failed_routes>0)wrap.append(node("div",diag.failed_routes+" forespørsler feilet i denne kjøringen; øvrige treff beholdes.","muted"));
    if(Number.isFinite(diag.requests_last_day))wrap.append(node("div","Felles API-bruk: "+diag.requests_last_day+" / "+diag.day_limit+" siste 24 timer · "+diag.cache_hits+" gjenbrukte søk","muted"));
    if(diag.hotel_parse_stats&&Number.isFinite(diag.hotel_parse_stats.hotels)){const s=diag.hotel_parse_stats;wrap.append(node("div","Hoteller fra API: "+s.hotels+" · treff: "+s.accepted+" · uten pris: "+s.without_price+" · uten ID: "+s.without_identity+" · filtrert: "+s.filtered+" · uavklart skatt: "+s.unverified,"muted"));
      if(s.filtered)wrap.append(node("div","Filtre: stjerner "+s.filtered_stars+" · vurdering "+s.filtered_rating+" · fasiliteter "+s.filtered_features+" · avbestilling "+s.filtered_cancellation+" · navn "+s.filtered_name+" · avstand "+s.filtered_radius,"muted"));}
    if(Number.isFinite(diag.hotel_queries_per_run))wrap.append(node("div","Maks "+diag.hotel_queries_per_run+" ordinære hotellkall per kjøring; endres i grunninnstillinger.","muted"));
    if(diag.hotel_checked_stays?.length)wrap.append(node("div","Kontrollerte opphold i siste søk: "+diag.hotel_checked_stays.map(s=>s.check_in+" – "+s.check_out+" ("+(marketNames[s.market]||s.market)+")").join(" · "),"muted"));
    if(Number.isFinite(diag.hotel_requests_31d))wrap.append(node("div","Hotell-API: "+diag.hotel_requests_31d+" / "+diag.hotel_local_limit+" siste 31 dager · leverandørkvote "+(diag.hotel_provider_remaining??"ukjent"),"muted"));
    if(diag.backoff_seconds>0)wrap.append(node("div","Leverandørpause: ca. "+Math.ceil(diag.backoff_seconds/60)+" min ved siste oppdatering","muted"));
    const stats=node("div",undefined,"stats");
    for(const [label,value] of [[status?.state==="partial"?"Laveste pris i kontrollerte ruter":"Laveste observerte pris",good?money(Number(price.state)):"–"],[budget?.attributes.budget_mode==="per_night"?"Makspris per natt":"Makspris",money(max)]]){
      const stat=node("div",undefined,"stat");stat.append(node("div",label,"muted"),node("div",value,"number"));stats.append(stat);
    }
    wrap.append(stats);
    const observed=price?.attributes?.lowest_observed_offer;
    if(["ok","partial"].includes(status?.state)&&observed?.travel_type==="hotel"&&observed.tax_status!=="included_in_reported_total")wrap.append(node("div","Laveste observerte oppholdspris: "+money(observed.total_price)+" · "+(observed.tax_status==="taxes_excluded"?"før skatter og avgifter":"skatter og avgifter ikke bekreftet")+" · ikke bekreftet budsjettpris","muted"));
    if(h.user?.is_admin){
      const archiveButton=node("button","Lagringsinnstillinger");archiveButton.onclick=()=>this.openArchive();wrap.append(archiveButton);
      if(this.archiveView)wrap.append(this.archivePanel());
      const controls=node("div",undefined,"actions"), enabled=diag.watch_enabled!==false;
      const toggle=node("button",enabled?"Pause søket":"Aktiver søket");toggle.disabled=!!this.busy;toggle.onclick=()=>this.action("travel_assistant","update_watch",{entity_id:c.status_entity,enabled:!enabled});controls.append(toggle);
      const edit=node("button",this.editWatch?"Lukk prisinnstillinger":"Endre prisgrense");edit.onclick=()=>{this.editWatch=!this.editWatch;this.watchDraft=null;this.render();};controls.append(edit);
      const configure=node("a","Alle innstillinger for varselet","settings");
      configure.href="/config/integrations/integration/travel_assistant";
      configure.title="Velg "+(status?.attributes.travel_name||"reisevarselet")+" og åpne konfigurasjonen";
      controls.append(configure);
      const duplicate=node("button","Dupliser varsel");duplicate.disabled=!!this.busy;duplicate.onclick=()=>this.action("travel_assistant","duplicate_watch",{entity_id:c.status_entity});controls.append(duplicate);
      const test=node("button","Test mobilvarsel");test.disabled=!!this.busy||!diag.notification_count;test.onclick=()=>this.action("travel_assistant","test_mobile",{entity_id:c.status_entity});controls.append(test);wrap.append(controls);
      if(this.editWatch){const form=node("div",undefined,"stat");this.watchDraft??={budget:budget?.attributes.configured_budget||25000,price_drop_percent:diag.price_drop_percent||0};
        for(const [key,label,min,max] of [["budget","Makspris (kr)",1,10000000],["price_drop_percent","Prisfall (%)",0,90]]){const line=node("label",label+" ");const input=node("input");input.type="number";input.min=String(min);input.max=String(max);input.value=String(this.watchDraft[key]);input.oninput=()=>{this.watchDraft[key]=input.value;};line.append(input);form.append(line);}
        const save=node("button","Lagre");save.disabled=!!this.busy;save.onclick=()=>{const b=Number(this.watchDraft.budget),p=Number(this.watchDraft.price_drop_percent);if(!Number.isInteger(b)||b<1||b>10000000||!Number.isInteger(p)||p<0||p>90){this.error="Ugyldig makspris eller prisfall.";this.render();return;}this.action("travel_assistant","update_watch",{entity_id:c.status_entity,budget:b,price_drop_percent:p});};form.append(save);wrap.append(form);}
    }
    const hist=node("button","Prishistorikk for søket");hist.onclick=()=>this.openHistory("search","Laveste pris i søket");wrap.append(hist);
    if(this.historyView)wrap.append(this.historyPanel());
    const tabs=node("div",undefined,"tabs");
    for(const [key,label] of [["offers","Tilbud ("+offers.length+")"],["budget","Innenfor budsjett ("+offers.filter(o=>o.budget_match===true).length+")"],["favorites","Favoritter ("+hotels.length+")"]]){
      const tab=node("button",label,(this.tab||"offers")===key?"selected":"");tab.setAttribute("aria-pressed",String((this.tab||"offers")===key));tab.onclick=()=>{this.tab=key;this.render();};tabs.append(tab);
    }
    wrap.append(tabs);
    if(this.error){const err=node("div",this.error,"error");err.setAttribute("role","alert");wrap.append(err);}
    const favoriteTab=this.tab==="favorites";
    const items=favoriteTab?hotels:this.tab==="budget"?offers.filter(o=>o.budget_match===true):[...offers];
    if(!favoriteTab&&Number(price?.attributes.returned_offer_count)>offers.length)wrap.append(node("div","Viser "+offers.length+" av "+price.attributes.returned_offer_count+" observerte tilbud i siste søk.","muted"));
    if(!favoriteTab&&items.length){
      const sort=node("select"),label=node("label","Sorter: ");
      for(const [key,text] of [["price","Laveste pris"],["discount","Største dokumenterte prisfall"],["guest","Gjestevurdering"],["duration","Korteste reisetid"]]){const option=node("option",text);option.value=key;sort.append(option);}
      sort.value=this.offerSort||"price";sort.onchange=()=>{this.offerSort=sort.value;this.render();};label.append(sort);wrap.append(label);
      const numeric=(value,fallback)=>Number.isFinite(value)?value:fallback;
      items.sort((a,b)=>{switch(this.offerSort){case "discount":return numeric(b.comparison?.discount_percent,-Infinity)-numeric(a.comparison?.discount_percent,-Infinity)||a.total_price-b.total_price;case "guest":return numeric(b.guest_rating,-Infinity)-numeric(a.guest_rating,-Infinity)||a.total_price-b.total_price;case "duration":return numeric(a.flight_metrics?.duration_minutes,Infinity)-numeric(b.flight_metrics?.duration_minutes,Infinity)||a.total_price-b.total_price;default:return a.total_price-b.total_price;}});
    }
    const list=node("div",undefined,"list");
    if(!items.length)wrap.append(node("div",favoriteTab?"Ingen lagrede favoritthoteller.":good?"Ingen tilbud i dette søket.":"Ingen oppdaterte tilbud tilgjengelig.","empty"));
    for(const item of items){
      const offer=favoriteTab?item.current_offer:item, hotel=offer||item;
      const art=node("article"), url=safeUrl(hotel.hotel_image);
      if(url){const img=node("img");img.src=url;img.alt=hotel.hotel_name||"Hotell";img.loading="lazy";img.referrerPolicy="no-referrer";img.onerror=()=>img.remove();art.append(img);}
      const body=node("div",undefined,"body");body.append(node("p",hotel.hotel_name||"Hotell","hotel"),node("div",[hotel.destination_name,hotel.country_name,hotel.rating?hotel.rating+" ★":null,hotel.guest_rating?"Gjester "+hotel.guest_rating:null].filter(Boolean).join(" · "),"muted"));
      if(offer){
        body.append(node("div",money(offer.total_price),"price"),node("div",[offer.departure_date?.slice(0,10),offer.return_date?.slice(0,10),offer.number_of_nights+" netter",offer.origin_airport_code,offer.supplier_name].filter(Boolean).join(" · "),"muted"));
        if(offer.budget_match===true)body.append(node("div",offer.original_currency?"Innenfor budsjett ved referansekurs":"Innenfor budsjett","positive"));
        showMarkets(body,offer);
        if(offer.room_type)body.append(node("div",offer.room_type,"muted"));
        const fm=offer.flight_metrics||{};
        if(Number.isFinite(fm.duration_minutes))body.append(node("div","Lengste vei: "+Math.floor(fm.duration_minutes/60)+" t "+fm.duration_minutes%60+" min","muted"));
        if(Number.isFinite(fm.stops))body.append(node("div","Maks "+fm.stops+" mellomlandinger per vei","muted"));
        if(fm.marketing_airlines?.length)body.append(node("div","Markedsførende flyselskap: "+fm.marketing_airlines.join(", "),"muted"));
        for(const [kind,alt] of Object.entries(offer.alternatives||{})){
          const line=node("div",undefined,"positive");
          line.append(node("span",(kind==="airport"?"Alternativ avreiseflyplass "+alt.origin_airport_code:"Alternative datoer "+alt.departure_date.slice(0,10))+" · "+money(alt.difference_nok)+" lavere observert pris. "));
          const url=safeUrl(alt.url);if(url){const a=node("a","Se alternativ","link");a.href=url;a.target="_blank";a.rel="noopener noreferrer";line.append(a);}body.append(line);
        }
        const climate=offer.climate;
        if(climate){body.append(node("div",[climate.day_c.toFixed(1)+" °C dag",climate.night_c.toFixed(1)+" °C natt",climate.sun_hours.toFixed(1)+" t sol/dag",climate.precip_mm.toFixed(1)+" mm/dag"].join(" · "),"muted"),node("div","Historisk klima for reiseperioden · Open-Meteo / ERA5 "+climate.baseline_start+"–"+climate.baseline_end,"muted"));}
        else if(Number.isFinite(offer.temp_air_day))body.append(node("div","Forventet dagtemperatur: "+offer.temp_air_day+" °C (Restplass)","muted"));
        if(Number.isFinite(offer.temp_water))body.append(node("div","Forventet badetemperatur: "+offer.temp_water+" °C (Restplass)","muted"));
        const bag=offer.bag_info||{};
        if(Number.isFinite(offer.distance_km))body.append(node("div",new Intl.NumberFormat("nb-NO",{maximumFractionDigits:2}).format(offer.distance_km)+" km i luftlinje fra "+offer.distance_reference,"muted"));
        if(offer.travel_type==="hotel")body.append(node("div","Kun hotell · "+(offer.tax_status==="included_in_reported_total"?"oppgitte skatter og gebyrer medregnet":offer.tax_status==="taxes_excluded"?"pris før skatter og gebyrer":"skatter og gebyrer ikke bekreftet")+" · "+(offer.free_cancellation?"Gratis avbestilling rapportert":"Avbestillingsvilkår må kontrolleres"),"muted"));
        else body.append(node("div",bagLabel(offer),"muted"));
        if(offer.baggage_warning)body.append(node("div","Totalpris med ønsket bagasje er ukjent. "+(offer.potential_match?"Mulig budsjettreff, ikke bekreftet.":""),"muted"));
        const compare=offer.comparison||{};
        if(compare.new_record)body.append(node("div","Ny laveste observerte pris","positive"));
        if(Number.isFinite(compare.previous_all_time_low))body.append(node("div","Tidligere prisrekord: "+money(compare.previous_all_time_low),"muted"));
        if(Number.isFinite(compare.discount_percent))body.append(node("div",Math.abs(compare.discount_percent)+" % "+(compare.discount_percent>=0?"under":"over")+" tidligere 30-dagers median ("+compare.days_observed+" dager observert)",compare.discount_percent>0?"positive":"muted"));
        if(offer.history_key&&(offer.travel_type!=="hotel"||offer.tax_status==="included_in_reported_total")){const hist=node("button","Prishistorikk");hist.onclick=()=>this.openHistory(offer.history_key,hotel.hotel_name||"Tilbud");body.append(hist);}
        const cap=budget?.attributes.budget_mode==="per_night"?max*offer.number_of_nights:max;
        if(offer.budget_match===true&&Number.isFinite(cap)&&Number.isFinite(offer.budget_price))body.append(node("div","Budsjettmargin · "+money(cap-offer.budget_price),"positive"));
      } else body.append(node("div","Ingen aktuell pris i siste søk","muted"));
      if(favoriteTab&&item.history_key){const history=node("button","Historikk fra lagret treff");history.onclick=()=>this.openHistory(item.hotel_key,item.hotel_name+" · lagret reise",30,true);body.append(history);}
      if(favoriteTab&&h.user?.is_admin&&["package","hotel"].includes(budget?.attributes.travel_type)){
        if(item.watch_entry_id){const a=node("a","Administrer eget varsel","settings");a.href="/config/integrations/integration/travel_assistant";body.append(a);}
        else {const settings=node("details");settings.append(node("summary","Opprett eget prisvarsel"));
          const label=node("label","Makspris (kr) ");const amount=node("input");amount.type="number";amount.min="1";amount.max="10000000";amount.value=Number.isFinite(max)?String(max):"25000";label.append(amount);
          const basis=node("select");for(const [value,name] of [["total","Totalt"],["per_person","Per person"],["per_night","Per natt"]]){const o=node("option",name);o.value=value;basis.append(o);}
          basis.value=budget?.attributes.budget_mode==="per_night"?"per_night":"total";
          const drop=node("input");drop.type="number";drop.min="0";drop.max="90";drop.value="0";const dropLabel=node("label","Prisfall i prosent (0 = av) ");dropLabel.append(drop);
          const dates=node("select");const inherited=node("option","Samme datoer som varselet");inherited.value="inherit";dates.append(inherited);if(budget?.attributes.travel_type==="package"){const flex=node("option","Fleksible datoer fremover");flex.value="flexible";dates.append(flex);}
          const create=node("button","Opprett varsel");create.disabled=!!this.busy;create.onclick=()=>{const n=Number(amount.value),pct=Number(drop.value);if(!amount.checkValidity()||!Number.isSafeInteger(n)||n<1){amount.reportValidity();return;}if(!drop.checkValidity()||!Number.isSafeInteger(pct)){drop.reportValidity();return;}this.action("travel_assistant","create_favorite_watch",{entity_id:c.favorites_entity,hotel_key:item.hotel_key,budget:n,budget_mode:basis.value,price_drop_percent:pct,date_choice:dates.value});};
          settings.append(label,basis,dates,dropLabel,create,node("div","Arver datoer, reisende og øvrige filtre. Eget søk kan redigeres i innstillinger.","muted"));body.append(settings);}
      }
      const actions=node("div",undefined,"actions"), link=safeUrl(offer?.url);
      if(link){const a=node("a",offer?.travel_type==="hotel"?"Se hotellsøk":"Se tilbud","link");a.href=link;a.target="_blank";a.rel="noopener noreferrer";actions.append(a);}
      const saved=hotels.some(x=>x.hotel_key===item.hotel_key), button=node("button",saved?"♥ Fjern":"♡ Lagre");button.setAttribute("aria-label",saved?"Fjern favoritthotell":"Lagre favoritthotell");button.disabled=!!this.busy||!item.hotel_key;button.onclick=()=>this.action("travel_assistant","toggle_favorite",{entity_id:c.favorites_entity,hotel_key:item.hotel_key});if(item.hotel_key)actions.append(button);body.append(actions);art.append(body);list.append(art);
    }
    wrap.append(list,node("p","Observerte reisepriser. Priser og tilgjengelighet kan endres før bestilling. Favoritter kan få egne prisvarsler med arvede søkekriterier.","muted"));
    const settings=node("a","Administrer reisesøk","settings");settings.href="/config/integrations/integration/travel_assistant";wrap.append(settings);card.append(wrap);root.replaceChildren(css,card);
  }
}
if(!customElements.get("travel-assistant-editor"))customElements.define("travel-assistant-editor",TravelAssistantEditor);
if(!customElements.get("travel-assistant-card"))customElements.define("travel-assistant-card",TravelAssistantCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="travel-assistant-card"))window.customCards.push({type:"travel-assistant-card",name:"Travel Assistant",description:"Pakkereiser, priser og favoritthoteller"});

/* Overview discovers only entities already visible to the logged-in HA user. */
class TravelAssistantOverview extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.scheduleDraft=new Map();this.resultPages=new Map();}
  static getStubConfig(){return {type:"custom:travel-assistant-overview"};}
  setConfig(config){this.config={...config};this.render();}
  set hass(hass){this._hass=hass;if(this.detail&&this.detail.isConnected){this.detail.hass=hass;return;}const refs=Object.values(hass.states||{}).filter(s=>s.attributes?.travel_entry_id);const previous=this._viewStates||[];const admin=!!hass.user?.is_admin;if(admin===this._admin&&refs.length===previous.length&&refs.every((v,i)=>v===previous[i]))return;this._viewStates=refs;this._admin=admin;this.render();}
  getCardSize(){return 6;}
  async act(service,c,changes={}){
    if(this.busy)return;this.busy=true;this.error="";this.render();
    try{if(service==="search_now")await this._hass.callService("button","press",{entity_id:c.refresh_entity});else await this._hass.callService("travel_assistant",service,{entity_id:c.status_entity,...changes});}
    catch(err){this.error=err?.message||"Handlingen feilet.";}
    finally{this.busy=false;this.render();}
  }
  openDetail(c,tab="offers",history=null){this.selected=c.entity;this.initialTab=tab;this.initialHistory=history;this.detail=null;this.render();}
  async loadResults(r,offset=0){
    const key=r.c.entity,opts={within_budget:!!this.onlyBudget,group_hotels:!!this.groupHotels},stamp=r.price?.attributes.snapshot,token=Symbol();
    this.resultPages.set(key,{loading:true,token});this.render();
    try{const response=await this._hass.callWS({type:"call_service",domain:"travel_assistant",service:"get_results",service_data:{entity_id:key,offset,...opts,...(stamp?{snapshot:stamp}:{})},return_response:true});if(this.resultPages.get(key)?.token===token)this.resultPages.set(key,{...response.response,offset,...opts});}
    catch(err){if(this.resultPages.get(key)?.token===token)this.resultPages.set(key,{error:err?.message||"Kunne ikke hente treff"});}this.render();
  }
  renderSection(card,rows,mode){
    const h=this._hass;
    if(!rows.length){card.append(node("p","Ingen reisevarsler er tilgjengelige."));return;}
    if(mode==="results"){
      const filters=node("div",undefined,"fields"),select=node("select"),label=node("label","Reisevarsel");
      for(const [value,name] of [["all","Alle varsler"],...rows.map(r=>[r.c.entity,r.c.title])]){const opt=node("option",name);opt.value=value;select.append(opt);}
      select.value=this.filterWatch||"all";select.onchange=()=>{this.filterWatch=select.value;this.render();};label.append(select);filters.append(label);
      const budget=node("label","Kun innenfor budsjett"),check=node("input");check.type="checkbox";check.checked=!!this.onlyBudget;check.onchange=()=>{this.onlyBudget=check.checked;this.resultPages.clear();this.render();};budget.append(check);filters.append(budget);
      const group=node("label","Ett treff per hotell"),toggle=node("input");toggle.type="checkbox";toggle.checked=!!this.groupHotels;toggle.onchange=()=>{this.groupHotels=toggle.checked;this.resultPages.clear();this.render();};group.append(toggle);filters.append(group);card.append(filters);
    }
    for(const r of rows){
      if(mode==="results"&&this.filterWatch&&this.filterWatch!=="all"&&r.c.entity!==this.filterWatch)continue;
      const a=r.status?.attributes||{},valid=["ok","partial"].includes(r.status?.state);
      const box=node("div",undefined,"watch"),head=node("div",undefined,"row");
      head.append(node("h3",r.c.title),node("span",states[r.status?.state]||"Ukjent","muted"));box.append(head);
      if(mode==="schedule"){
        const schedule=a.schedule_mode||"interval",draft=this.scheduleDraft.get(r.c.entity)||{schedule_mode:schedule,search_times:(a.search_times||[]).join(", ")||"08:00",interval:a.configured_interval||60};
        box.append(node("div",schedule==="manual"?"Kun manuelle søk":schedule==="fixed"?"Faste søketider: "+(a.search_times||[]).join(", "):"Hvert "+(a.effective_interval??"–")+" minutt","muted"));
        if(h.user?.is_admin){
          const fields=node("div",undefined,"fields"),modeLabel=node("label","Søkemåte"),select=node("select");
          for(const [value,name] of [["interval","Med intervall"],["fixed","Faste klokkeslett"],["manual","Kun manuelt"]]){const o=node("option",name);o.value=value;select.append(o);}
          select.value=draft.schedule_mode;modeLabel.append(select);fields.append(modeLabel);
          select.onchange=()=>{draft.schedule_mode=select.value;this.scheduleDraft.set(r.c.entity,draft);this.render();};
          const daily=a.watch_mode==="market"||r.budget?.attributes.travel_type==="hotel";
          if(draft.schedule_mode==="fixed"){
            const stamps=draft.search_times.split(",").map(t=>t.trim()).filter(Boolean);
            if(!stamps.length)stamps.push("08:00");
            const setTimes=values=>{draft.search_times=values.join(", ");this.scheduleDraft.set(r.c.entity,draft);this.render();};
            for(const [i,stamp] of stamps.entries()){
              const label=node("label","Søketid "+(i+1)),input=node("input");input.type="time";input.value=stamp;input.required=true;input.onchange=()=>{stamps[i]=input.value;setTimes(stamps);};label.append(input);fields.append(label);
              if(stamps.length>1){const remove=node("button","Fjern");remove.onclick=()=>setTimes(stamps.filter((_,j)=>j!==i));fields.append(remove);}
            }
            if(!daily&&stamps.length<24){const add=node("button","+ Legg til tid");add.onclick=()=>{const next=Array.from({length:24},(_,i)=>String(i).padStart(2,"0")+":00").find(t=>!stamps.includes(t));if(next)setTimes([...stamps,next]);};fields.append(add);}
          }else if(draft.schedule_mode==="interval"&&a.watch_mode!=="market"){
            const label=node("label","Intervall i minutter"),input=node("input");input.type="number";input.min=daily?"1440":"60";input.max=daily?"10080":"1440";input.step="1";input.value=String(draft.interval);input.oninput=()=>{draft.interval=Number(input.value);this.scheduleDraft.set(r.c.entity,draft);};label.append(input);fields.append(label);
          }
          const save=node("button","Lagre søkeplan");save.disabled=!!this.busy;save.onclick=()=>{const changes={schedule_mode:draft.schedule_mode,search_times:draft.search_times};if(draft.schedule_mode==="interval"&&a.watch_mode!=="market"){const lo=daily?1440:60,hi=daily?10080:1440;if(!Number.isInteger(draft.interval)||draft.interval<lo||draft.interval>hi){this.error="Velg et gyldig intervall mellom "+lo+" og "+hi+" minutter.";this.render();return;}changes.interval=draft.interval;}this.act("update_watch",r.c,changes);};fields.append(save);box.append(fields);
          box.append(node("div","Minst én time mellom faste søk. Hotell og markedsmodus: ett tidspunkt per dag. Intervall kan også velges her.","muted"));
        }
        const now=node("button","Søk nå");now.disabled=!!this.busy||a.watch_enabled===false;now.onclick=()=>this.act("search_now",r.c);box.append(now);card.append(box);continue;
      }
      if(mode==="history"){
        const button=node("button","Vis prishistorikk for søket");button.onclick=()=>this.openDetail(r.c,"offers",{key:"search",label:"Laveste pris i "+r.c.title});box.append(button);
        const saved=h.states[r.c.favorites_entity]?.attributes.hotels||[];
        for(const item of saved){if(!item.history_key)continue;const row=node("div",undefined,"row"),b=node("button","Vis historikk");b.onclick=()=>this.openDetail(r.c,"favorites",{key:item.hotel_key,label:item.hotel_name+" · lagret reise",favorite:true});row.append(node("span",item.hotel_name),b);box.append(row);}
        card.append(box);continue;
      }
      const saved=h.states[r.c.favorites_entity]?.attributes.hotels||[];
      let items=mode==="favorites"?saved:[];
      if(mode==="results"){
        const page=this.resultPages.get(r.c.entity),total=r.price?.attributes.returned_offer_count;
        if(valid&&(!page||page.snapshot!==r.price?.attributes.snapshot)&&!page?.loading&&!page?.error){const load=node("button","Vis alle treff");load.onclick=()=>this.loadResults(r);box.append(node("div",(total??0)+" observerte tilbud i siste søk","muted"),load);card.append(box);continue;}
        if(page?.loading){box.append(node("div","Henter treff…","muted"));card.append(box);continue;}
        if(page?.error){const retry=node("button","Last listen på nytt");retry.onclick=()=>this.loadResults(r);box.append(node("div",page.error,"error"),retry);card.append(box);continue;}
        if(valid&&page){items=page.offers||[];const nav=node("div",undefined,"row");nav.append(node("span",(items.length?page.offset+1:0)+"–"+(page.offset+items.length)+" av "+page.total+(this.groupHotels?" hoteller":" tilbud")+" · "+page.hotels+" unike hoteller","muted"));const prev=node("button","Forrige");prev.disabled=page.offset===0;prev.onclick=()=>this.loadResults(r,Math.max(0,page.offset-50));const next=node("button","Neste");next.disabled=page.offset+items.length>=page.total;next.onclick=()=>this.loadResults(r,page.offset+50);nav.append(prev,next);box.append(nav);}
      }
      if(!items.length)box.append(node("p",mode==="favorites"?"Ingen lagrede hoteller.":"Ingen aktuelle treff i denne visningen.","muted"));
      const grid=node("div",undefined,mode==="results"?"result-list":"cards");
      for(const item of items){
        const offer=mode==="favorites"?item.current_offer:item,hotel=offer||item,art=node("article",undefined,"offer"),url=safeUrl(hotel.hotel_image);
        if(url){const img=node("img");img.src=url;img.alt=hotel.hotel_name||"Reise";img.loading="lazy";img.referrerPolicy="no-referrer";img.onerror=()=>img.remove();art.append(img);}
        const body=node("div",undefined,"body");
        body.append(node("strong",hotel.hotel_name||"Reise"),node("div",[hotel.destination_name,hotel.country_name,hotel.rating?hotel.rating+" ★":null,hotel.guest_rating?"Gjester "+hotel.guest_rating:null].filter(Boolean).join(" · "),"muted"));
        body.append(node("div",offer?money(offer.total_price):"Ingen aktuell pris","price"));
        if(offer?.travel_type==="hotel"&&offer.tax_status!=="included_in_reported_total")body.append(node("div",offer.tax_status==="taxes_excluded"?"Pris før skatter og gebyrer":"Skatter og gebyrer ikke bekreftet","muted"));
        if(offer){body.append(node("div",[offer.departure_date?.slice(0,10),offer.return_date?.slice(0,10),offer.origin_airport_code,offer.supplier_name].filter(Boolean).join(" · "),"muted"),node("div",bagLabel(offer),"muted"));if(offer.baggage_warning)body.append(node("div","Total med ønsket bagasje ukjent"+(offer.potential_match?" · mulig budsjettreff":""),"muted"));if(offer.budget_match===true)body.append(node("div",offer.original_currency?"Innenfor budsjett ved referansekurs":"Innenfor budsjett","muted"));if(offer.hotel_offer_count)body.append(node("div",offer.hotel_offer_count+" tilbud for hotellet","muted"));showMarkets(body,offer);}
        const actions=node("div",undefined,"row"),link=safeUrl(offer?.url);
        if(link){const a=node("a","Se tilbud");a.href=link;a.target="_blank";a.rel="noopener noreferrer";actions.append(a);}
        const isSaved=saved.some(x=>x.hotel_key===item.hotel_key);
        if(item.hotel_key&&["package","hotel"].includes(r.budget?.attributes.travel_type)){const b=node("button",isSaved?"♥ Fjern favoritt":"♡ Lagre favoritt");b.disabled=!!this.busy;b.onclick=()=>this.act("toggle_favorite",r.c,{entity_id:r.c.favorites_entity,hotel_key:item.hotel_key});actions.append(b);}
        if((mode==="favorites"&&item.history_key)||(offer?.history_key&&(offer.travel_type!=="hotel"||offer.tax_status==="included_in_reported_total"))){const b=node("button","Prishistorikk");b.onclick=()=>this.openDetail(r.c,mode==="favorites"?"favorites":"offers",mode==="favorites"&&item.history_key?{key:item.hotel_key,label:item.hotel_name+" · lagret reise",favorite:true}:{key:offer.history_key,label:hotel.hotel_name});actions.append(b);}
        if(mode==="favorites"){const b=node("button",item.watch_entry_id?"Administrer hotellvarsel":"Opprett hotellvarsel");b.onclick=()=>this.openDetail(r.c,"favorites");actions.append(b);}
        body.append(actions);art.append(body);grid.append(art);
      }
      box.append(grid);card.append(box);
    }
    card.append(node("p","Observerte tilbud, ikke garanterte bookingpriser. Historikken er avgrenset til samme søk eller lagret reisetreff.","muted"));
  }
  render(){
    if(!this.config||!this._hass)return;
    const h=this._hass,configs=watchConfigs(h);
    if(this.selected){
      const c=configs.find(x=>x.entity===this.selected);
      if(c&&this.detail&&this.detail.isConnected)return;
      if(c){const back=node("button","← Tilbake");back.onclick=()=>{this.selected=null;this.detail=null;this.render();};this.detail=document.createElement("travel-assistant-card");this.detail.setConfig(c);this.detail.tab=this.initialTab||"offers";this.detail.hass=h;this.shadowRoot.replaceChildren(back,this.detail);if(this.initialHistory){const x=this.initialHistory;this.initialHistory=null;this.detail.openHistory(x.key,x.label,30,!!x.favorite);}return;}
      this.selected=null;this.detail=null;
    }
    const css=node("style");css.textContent="ha-card{padding:16px}.row{display:flex;gap:8px;align-items:center;justify-content:space-between;flex-wrap:wrap}.watch{border-top:1px solid var(--divider-color);padding:12px 0}.muted{font-size:13px;color:var(--secondary-text-color)}button{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:9px;padding:8px;cursor:pointer}a{color:var(--primary-color)}h2{margin:0 0 10px}.error{color:var(--error-color)}";
    css.textContent+=".result-list{display:grid;gap:8px;margin:12px 0}.result-list .offer{display:flex;align-items:center}.result-list .offer img{width:100px;height:100px;flex-shrink:0}.result-list .body{flex:1;min-width:0}.result-list .price{font-size:20px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:12px;margin:12px 0}.offer{border:1px solid var(--divider-color);border-radius:12px;overflow:hidden}.offer img{display:block;width:100%;height:150px;object-fit:cover}.body{padding:12px}.price{font-size:23px;font-weight:650;margin:8px 0}.fields{display:flex;flex-wrap:wrap;gap:10px;align-items:end}.fields label{display:grid;gap:5px}.fields input,.fields select{padding:8px;border:1px solid var(--divider-color);border-radius:8px;background:var(--card-background-color);color:var(--primary-text-color);font:inherit}.fields input{max-width:240px}.muted{line-height:1.5}.watch h3{margin:0 0 6px}.row a{padding:8px 0}";
    const mode=this.config.view||"overview",card=node("ha-card"),title=node("h2",this.config.title||"Travel Assistant"),stats=node("div",undefined,"row");
    const allRows=configs.map(c=>({c,status:h.states[c.status_entity],price:h.states[c.entity],budget:h.states[c.budget_entity]}));
    const rows=mode==="hotel"?allRows.filter(r=>r.budget?.attributes.travel_type==="hotel"):allRows;
    const active=rows.filter(r=>r.status?.attributes.watch_enabled===true).length;
    const rest=rows.filter(r=>Number.isFinite(r.status?.attributes.requests_last_day)).map(r=>r.status.attributes);
    const used=rest.length?Math.max(...rest.map(r=>r.requests_last_day)):null;
    const counts=rows.map(r=>h.states[r.c.matches_entity]?.state).filter(v=>v!=null&&/^\d+$/.test(v)).map(Number);
    stats.append(node("strong",active+" aktive / "+rows.length+" varsler"),node("span",counts.length?counts.reduce((a,b)=>a+b,0)+" budsjettreff i varsler":"Budsjettreff ukjent","muted"),node("span",used===null?"API-kvote ukjent":used+" / "+rest[0].day_limit+" API-kall siste døgn","muted"));
    card.append(title,stats);
    if(this.error)card.append(node("div",this.error,"error"));
    if(mode==="hotel"){
      const nav=node("div",undefined,"row");
      for(const [key,label] of [["overview","Mine hotellsøk"],["results","Hotelltreff"],["favorites","Favoritter"],["history","Prishistorikk"],["schedule","Søkeplan"]]){const b=node("button",label);b.disabled=(this.hotelView||"overview")===key;b.onclick=()=>{this.hotelView=key;this.filterWatch="all";this.render();};nav.append(b);}card.append(nav);
      if(h.user?.is_admin){const a=node("a","Datakilder og API-er / opprett hotellsøk");a.href="https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant";a.target="_blank";a.rel="noopener noreferrer";card.append(a,node("p","Velg Datakilder og API-er først. API-nøkkelen deles mellom alle hotellsøk.","muted"));}
      if(this.hotelView&&this.hotelView!=="overview"){this.renderSection(card,rows,this.hotelView);this.shadowRoot.replaceChildren(css,card);return;}
    }else if(mode!=="overview"){this.renderSection(card,rows,mode);this.shadowRoot.replaceChildren(css,card);return;}
    for(const r of rows){
      const a=r.status?.attributes||{},offer=r.price?.attributes.best_offer,valid=["ok","partial"].includes(r.status?.state)&&r.price?.state!=="unavailable"&&r.price?.state!=="unknown";
      const wrap=node("div",undefined,"watch"),line=node("div",undefined,"row"),left=node("div");
      left.append(node("strong",r.c.title),node("div",(states[r.status?.state]||"Ukjent")+" · "+(r.budget?.attributes.travel_type||"reise"),"muted"));
      line.append(left,node("strong",valid?money(Number(r.price.state)):"–"));wrap.append(line);
      const observed=r.price?.attributes?.lowest_observed_offer;
      if(["ok","partial"].includes(r.status?.state)&&observed?.travel_type==="hotel"&&observed.tax_status!=="included_in_reported_total")wrap.append(node("div","Observert "+money(observed.total_price)+" · skatter/avgifter ikke bekreftet","muted"));
      if(valid&&offer){wrap.append(node("div",[offer.destination_name,offer.origin_airport_code,offer.number_of_nights+" netter"].filter(Boolean).join(" · "),"muted"));
        if(Number.isFinite(offer.comparison?.discount_percent))wrap.append(node("div",offer.comparison.discount_percent+" % mot tidligere median","muted"));}
      const actions=node("div",undefined,"row"),open=node("button","Åpne varsel");open.onclick=()=>this.openDetail(r.c);actions.append(open);
      const search=node("button","Søk nå");search.disabled=!!this.busy||a.watch_enabled===false;search.onclick=()=>this.act("search_now",r.c);actions.append(search);
      if(h.user?.is_admin){
        const pause=node("button",a.watch_enabled===false?"Aktiver":"Pause");pause.disabled=!!this.busy;pause.onclick=()=>this.act("update_watch",r.c,{enabled:a.watch_enabled===false});actions.append(pause);
        const copy=node("button","Dupliser");copy.disabled=!!this.busy;copy.onclick=()=>this.act("duplicate_watch",r.c);actions.append(copy);
        const test=node("button","Test mobil");test.disabled=!!this.busy||!a.notification_count;test.onclick=()=>this.act("test_mobile",r.c);actions.append(test);
      }
      wrap.append(actions);card.append(wrap);
    }
    if(!rows.length)card.append(node("p","Ingen komplette reisevarsler er tilgjengelige."));
    if(h.user?.is_admin){const footer=node("div",undefined,"row"),add=node("a","+ Nytt reisevarsel"),manage=node("a","Innstillinger");
      add.href="https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant";add.target="_blank";add.rel="noopener noreferrer";manage.href="/config/integrations/integration/travel_assistant";footer.append(add,manage);card.append(footer);}
    card.append(node("p","Prisene gjelder forskjellige søk og er ikke direkte sammenlignbare. API-tallet er felles, ikke summert per varsel.","muted"));this.shadowRoot.replaceChildren(css,card);
  }
}
if(!customElements.get("travel-assistant-overview"))customElements.define("travel-assistant-overview",TravelAssistantOverview);
if(!window.customCards.some(c=>c.type==="travel-assistant-overview"))window.customCards.push({type:"travel-assistant-overview",name:"Travel Assistant – alle varsler",description:"Felles oversikt og administrasjon av reisevarsler"});
