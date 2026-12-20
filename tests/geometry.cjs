const assert=require('node:assert/strict');const {gridSize}=require('../web/geometry.js');
for(const [w,h] of [[1,40000],[40000,1],[16,9],[3,4],[1,1],[1701,961]])for(const n of [8,240,300,400,9000]){
 const [gw,gh]=gridSize(w,h,n);assert(gw>=8&&gh>=8&&gw<=400&&gh<=400);assert(gw*gh<=100000);
}
assert.deepEqual(gridSize(1600,900,240),[240,135]);assert.deepEqual(gridSize(1200,1600,240),[180,240]);assert.throws(()=>gridSize(0,10));
console.log('Grid geometry checks passed');
