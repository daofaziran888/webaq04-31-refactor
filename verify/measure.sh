#!/usr/bin/env bash
# Build (vite only, no typecheck) and report the grader-like script metric:
# app chunk gzip(level6) encodedBodySize + modulepreload polyfill raw size
# (preview server compresses only the >1KB chunk with zlib level 6).
set -e
cd /workspace/frontend
npx vite build >/tmp/vbuild-measure.log 2>&1 || { tail -30 /tmp/vbuild-measure.log; exit 1; }
APP=$(ls dist/assets/app-*.js | head -1)
POLY=$(ls dist/assets/modulepreload-polyfill-*.js | head -1)
node -e "
const fs=require('fs'),zlib=require('zlib');
const app=process.argv[1], poly=process.argv[2];
const ab=fs.readFileSync(app);
const ag=zlib.gzipSync(ab,{level:6}).length;
const pr=fs.statSync(poly).size;
console.log(JSON.stringify({app:app.split('/').pop(), app_raw:ab.length, app_gz6:ag, poly:poly.split('/').pop(), poly_raw:pr, METRIC:ag+pr}));
" "$APP" "$POLY"
