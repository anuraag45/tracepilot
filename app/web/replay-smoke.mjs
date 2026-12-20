import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try {
  const page=await browser.newPage();
  const errors=[],network=[];
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>network.push(r.resourceType()));
  await page.goto(process.argv[2],{waitUntil:'networkidle'});
  const options=await page.locator('option').count();
  assert.equal(options,3);
  for(const width of [1280,390]){
   await page.setViewportSize({width,height:900});
   for(let i=0;i<options;i++){
    await page.selectOption('select',{index:i});
    assert.equal(await page.locator('button').count(),5);
    for(const button of await page.locator('button').all()){
     await button.click();
     assert.ok((await page.innerText('#details')).includes('E-'+await page.innerText('#service')+'-'));
    }
    assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    assert.ok(!(await page.getAttribute('polyline','points')).includes('NaN'));
   }
  }
  assert.deepEqual(network,['document']);
  assert.deepEqual(errors,[]);
  console.log('Replay desktop and mobile passed, document only');
 } finally {await browser.close()}
})();

