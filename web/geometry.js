'use strict';
function gridSize(width,height,longEdge=240){
 if(![width,height,longEdge].every(n=>Number.isFinite(n)&&n>0))throw Error('图片和网格尺寸必须为正数。');
 let scale=Math.min(Math.min(longEdge,400)/Math.max(width,height),Math.sqrt(100000/(width*height)));
 let w=Math.max(8,Math.min(400,Math.floor(width*scale))),h=Math.max(8,Math.min(400,Math.floor(height*scale)));
 return [w,h];
}
if(typeof module!=='undefined')module.exports={gridSize};
