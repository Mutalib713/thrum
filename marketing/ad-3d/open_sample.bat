@echo off
title Thrum 3D Motion Graphics Sample Preview
echo ========================================================
echo  THRUM 3D MOTION GRAPHICS AD - SAMPLE PREVIEW
echo ========================================================
echo.
echo Starting local web server on port 8080...
start "" http://127.0.0.1:8080/sample.html
node -e "const http = require('http'), fs = require('fs'), path = require('path'); const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.ttf': 'font/ttf' }; http.createServer((req, res) => { const p = path.join(process.cwd(), decodeURIComponent(req.url.split('?')[0])); if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end('Not found'); } res.writeHead(200, { 'Content-Type': types[path.extname(p).toLowerCase()] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res); }).listen(8080, () => console.log('Server running! Open http://127.0.0.1:8080/sample.html\nPress Ctrl+C to close.'));"
