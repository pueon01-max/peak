import asyncio, sys, json, os
from playwright.async_api import async_playwright
BASE = {'original': {'roughness': .34, 'clearcoat': .55, 'envMapIntensity': 1.0, 'keep': .7, 'logo': 1.1, 'emboss': .2, 'rim': .12},
        'glass': {'transmission': 1, 'thickness': .6, 'ior': 1.5, 'roughness': .02, 'envMapIntensity': 1.5, 'keep': .45, 'logo': 1.1, 'rim': .4, 'film': .2, 'iridescence': .05, 'dispersion': 2}}
JOBS = [('ice_device', 'original'), ('clear_device', 'original'), ('tank', 'glass'), ('ice_kit', 'original'), ('clear_kit', 'original')] + [(f'drink_{k}', 'original') for k in ['mix', 'orange', 'cola', 'wine', 'whisky']]
if len(sys.argv) > 1: JOBS = [j for j in JOBS if j[0] in sys.argv[1:]]
OUT = 'matterlab/out'; IN = 'matterlab/inputs'
async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'])
        for name, mat in JOBS:
            ctx = await b.new_context(viewport={'width': 1600, 'height': 1100}, accept_downloads=True); pg = await ctx.new_page()
            pg.on('pageerror', lambda e: print('ERR', e, flush=True))
            await pg.goto('http://127.0.0.1:8766/index.html'); await pg.wait_for_timeout(3000)
            await pg.click('#objTab'); await pg.wait_for_timeout(1500)
            # clean RGBA inputs: turn off shadow / floor-reflection removal so glass bottoms and black bases stay
            for k in ['front', 'side', 'top', 'back', 'bottom']:
                await pg.set_input_files('#objIn-' + k, f'{IN}/{name}/{k}.png'); await pg.wait_for_timeout(1500)
                await pg.wait_for_function(f"!['loading','analyzing','empty'].includes(document.getElementById('objSlot-{k}').dataset.status)", timeout=180000)
                await pg.click('#objSlot-' + k, timeout=120000); await pg.wait_for_timeout(600)
                await pg.evaluate("()=>{for(const id of ['segShadow','segRefl']){const e=document.getElementById(id);e.checked=false;e.dispatchEvent(new Event('change'))}}"); await pg.wait_for_timeout(900)
                print(name, k, await pg.evaluate("document.getElementById('segInfo').textContent"), flush=True)
                await pg.click('#segApply', timeout=120000); await pg.wait_for_timeout(1500)
            await pg.wait_for_timeout(2000)
            await pg.wait_for_function("document.getElementById('objBusy').hidden", timeout=900000)
            print(name, 'built', await pg.evaluate("document.getElementById('objStatus').textContent"), flush=True)
            await pg.evaluate("([v])=>{const e=document.getElementById('objMat');e.value=v;e.dispatchEvent(new Event('change'))}", [mat]); await pg.wait_for_timeout(1500)
            P = BASE[mat]
            await pg.evaluate("(P)=>{for(const [k,v] of Object.entries(P)){const e=document.getElementById('objR-'+k);if(!e)continue;e.value=v;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))}}", P); await pg.wait_for_timeout(1500)
            await pg.screenshot(path=f'{OUT}/{name}_ui.png')
            for v in ['45', 'side', 'back']:
                await pg.click(f'#objView button[data-view="{v}"]'); await pg.wait_for_timeout(1800)
                await (await pg.query_selector('#objView')).screenshot(path=f'{OUT}/{name}_{v}.png')
            async with pg.expect_download(timeout=600000) as dl:
                await pg.click('#expGLB')
            d = await dl.value; await d.save_as(f'{OUT}/{name}.glb')
            print('ok', name, mat, os.path.getsize(f'{OUT}/{name}.glb'), flush=True); await ctx.close()
        await b.close()
asyncio.run(main())
