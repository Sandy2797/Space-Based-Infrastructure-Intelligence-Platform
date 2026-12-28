import { useEffect, useState, useRef, type PointerEvent } from 'react';
import { pilotCatalog, pilotImage } from '../api/client';
import './imagery.css';

const years = ['2022', '2026'];
const W = 2925, H = 2804;
const center = {x: .5, y: .5};
const clamp = (n:number, min=0, max=1) => Math.min(max, Math.max(min,n));

export default function Imagery() {
  const [catalog,setCatalog] = useState<Record<string,string>>({});
  const [urls,setUrls] = useState<Record<string,string>>({});
  const [error,setError] = useState(false);
  const [retry,setRetry] = useState(0);
  const [split,setSplit] = useState(false);
  const [cut,setCut] = useState(50);
  const [zeros,setZeros] = useState(false);
  const [zoom,setZoom] = useState(1);
  const [pos,setPos] = useState(center);
  const [pixel,setPixel] = useState('');
  const drag = useRef<{x:number;y:number;start:typeof center}|null>(null);
  useEffect(()=>{
    let active=true;
    const owned:string[] = [];
    setError(false);
    setUrls({});
    async function load(){
      const meta=await pilotCatalog();
      const images:Record<string,string>={};
      await Promise.all(years.flatMap(y=>['webp','png'].map(async ext=>{
        const name=y+'.'+ext;
        const blob=await pilotImage(name);
        if (!active) return;
        if (!(blob instanceof Blob)) throw Error();
        const url=URL.createObjectURL(blob);
        owned.push(url);
        images[name]=url;
      })));
      if(active){setCatalog(meta);setUrls(images);}
    }
    load().catch(()=>{if(active)setError(true);});
    return ()=>{active=false;owned.forEach(url=>URL.revokeObjectURL(url));};
  },[retry]);

  const edge=.5/zoom;
  function changeZoom(z:number){
    const e=.5/z;
    setZoom(z); setPixel('');
    setPos({x:clamp(pos.x,e,1-e),y:clamp(pos.y,e,1-e)});
  }
  function pointer(e:PointerEvent<HTMLDivElement>){
    const box=e.currentTarget.getBoundingClientRect();
    const x=(e.clientX-box.left)/box.width, y=(e.clientY-box.top)/box.height;
    const d=drag.current;
    if(d && e.currentTarget.hasPointerCapture(e.pointerId)){
      setPos({x:clamp(d.start.x-(x-d.x)/zoom,edge,1-edge),y:clamp(d.start.y-(y-d.y)/zoom,edge,1-edge)});
      setPixel(''); return;
    }
    const col=clamp(Math.floor((pos.x+(x-.5)/zoom)*W),0,W-1);
    const row=clamp(Math.floor((pos.y+(y-.5)/zoom)*H),0,H-1);
    setPixel((360005+10*col)+' E · '+(3336295-10*row)+' N');
    if(e.type==='pointerdown' && zoom>1){
      e.currentTarget.setPointerCapture(e.pointerId);drag.current={x,y,start:pos};
    }
  }
  const panel=(y:string)=>(
    <svg key={y} viewBox={[(pos.x-edge)*W,(pos.y-edge)*H,W/zoom,H/zoom].join(' ')}
      style={{clipPath:split && y==='2022'?'inset(0 '+(100-cut)+'% 0 0)':undefined}}
      aria-label={y+' Sentinel-2 preview'} role="img">
      <image href={urls[y+'.webp']} width={W} height={H} onError={()=>setError(true)}/>
      {zeros && <image href={urls[y+'.png']} width={W} height={H}/>}
      <polygon points="0.328,2771.220 35.421,0.561 2924.863,33.495 2897.035,2803.988" fill="none" stroke="#43e5cf" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
    </svg>);
  return <section className="nac21">
    <small>AREA 9 · NAC ORIGINAL AOI</small>
    <h1>Satellite imagery</h1>
    <p>Sentinel-2 RGB · 10 m pixels · 2,925 × 2,804 · EPSG:32636</p>
    <div className="nacBar">
      <button aria-pressed={!split} onClick={()=>setSplit(false)}>Side by side</button>
      <button aria-pressed={split} onClick={()=>setSplit(true)}>Compare slider</button>
      <label><input type="checkbox" checked={zeros} onChange={e=>setZeros(e.target.checked)}/> Highlight zero RGB</label>
      <button aria-label="Zoom out" disabled={zoom===1} onClick={()=>changeZoom(zoom/2)}>−</button>
      <strong>{zoom}×</strong>
      <button aria-label="Zoom in" disabled={zoom===8} onClick={()=>changeZoom(zoom*2)}>+</button>
      <button onClick={()=>{changeZoom(1);setCut(50);setZeros(false);}}>Reset</button>
    </div>
    {error?<p role="alert">Could not load the private views. <button onClick={()=>setRetry(retry+1)}>Retry</button></p>:
    !urls['2022.webp']?<p role="status">Loading satellite views…</p>:<>
      <div className={'nacGrid'+(split?' wipe':'')}>
        {(split?['both']:years).map(y=><div key={y} className="nacPane"
          style={{cursor:zoom>1?'grab':'crosshair',touchAction:zoom>1?'none':'pan-y'}}
          onPointerDown={pointer} onPointerMove={pointer} onLostPointerCapture={()=>{drag.current=null;}}>
          {split?<>{panel('2026')}{panel('2022')}<i style={{left:cut+'%'}}/></>:panel(y)}
          <b>{split?'2022':y}</b>{split&&<b className="later">2026</b>}
        </div>)}
      </div>
      {split&&<input type="range" aria-label="Reveal 2022 over 2026" min="0" max="100" value={cut} onChange={e=>setCut(Number(e.target.value))}/>}
      <p>{pixel || 'Point to inspect pixel coordinates'} · Drag when zoomed to pan both years.</p>
      <p>Teal outlines the study area. Pink marks all-zero pixels when enabled (918 in 2022 and 6,760 in 2026).</p>
      <details><summary>Source versions and limitations</summary>
        <p>Years come from filenames. Acquisition dates, composites and cloud masks are unconfirmed. Both previews use B4/B3/B2 and the same 200–4,900 display range. Visible differences alone cannot establish construction or permit status.</p>
        {years.map(y=><p key={y}>NAC_{y}.tif · Original · SHA-256 <code>{catalog[y]}</code></p>)}
      </details>
    </>}
  </section>;
}
