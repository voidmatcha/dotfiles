import {chromium} from 'playwright-core'
import {resolve,extname} from 'node:path'
import {pathToFileURL} from 'node:url'
import {writeFile} from 'node:fs/promises'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
const [file,out,...args]=process.argv.slice(2)
const [duration,fps,width,height,still]=args.map(Number)
if(![duration,fps,width,height].every(v=>v>0&&Number.isFinite(v))||
   ![width,height].every(v=>Number.isInteger(v)&&v%2===0)||
   (still!==undefined&&!(still>=0&&still<duration))||
   extname(out)!==(still===undefined?'.mp4':'.png')) throw Error('Expected film.html output.mp4 seconds fps width height OR film.html still.png seconds fps width height time')
const browser=await chromium.launch({channel:'chrome'})
let enc
try{
 const page=await browser.newPage({viewport:{width,height}})
 await page.route(/^https?:/,r=>r.abort())
 await page.goto(pathToFileURL(resolve(file)).href)
 await page.evaluate(async()=>{await document.fonts.ready})
 const frame=async t=>Buffer.from(await page.evaluate(async ({t,width,height})=>{
   await window.draw(t)
   const c=document.querySelector('canvas')
   if(c.width!==width||c.height!==height)throw Error('Canvas size mismatch')
   try { return c.toDataURL('image/png').split(',')[1] } catch (error) {
     if (error.name !== 'SecurityError') throw error
     throw new Error(error.message + ' Embed trusted image assets as data URLs before drawing.')
   }
 },{t,width,height}),'base64')
 if(still!==undefined)await writeFile(out,await frame(still))
 else{
  enc=spawn('ffmpeg',['-nostdin','-y','-v','error','-f','image2pipe','-framerate',String(fps),'-i','pipe:0','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',resolve(out)],{stdio:['pipe','ignore','inherit']})
  const done=once(enc,'close')
  for(let i=0;i<Math.round(duration*fps);i++){
   if(!enc.stdin.write(await frame(i/fps)))await once(enc.stdin,'drain')
  }
  enc.stdin.end()
  if((await done)[0]!==0)throw Error('Encode failed')
 }
}finally{enc?.kill();await browser.close()}
