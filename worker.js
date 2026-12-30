import template from './index.html'
const html = template.replace('Local mode','Online').replace('Only save content','Up to 10 minutes per clip. Only save content')
export default {
  async fetch(request, env) {
    const {origin,pathname} = new URL(request.url)
    const headers={'Content-Type':'text/html; charset=utf-8','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff'}
    if(pathname==='/robots.txt')return new Response('User-agent: *\nAllow: /\nSitemap: '+origin+'/sitemap.xml')
    if(pathname==='/sitemap.xml')return new Response('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'+origin+'/</loc></url></urlset>',{headers:{'Content-Type':'application/xml'}})
    if(pathname==='/')return new Response(html.replace('</head>','<link rel="canonical" href="'+origin+'/"></head>'),{headers})
    if(!['/save','/info'].includes(pathname))return new Response('Not found',{status:404})
    if(request.method!=='POST'||request.headers.get('Origin')!==origin||request.headers.get('Content-Type')!=='application/json')return new Response(null,{status:403})
    const size=Number(request.headers.get('Content-Length'))
    if(size>8192)return new Response(null,{status:413})
    if(!env.BACKEND_URL)return Response.json({error:'Video processing is not connected yet.'},{status:503})
    const payload=await request.text()
    if(payload.length>8192)return new Response(null,{status:413})
    const result=await fetch(env.BACKEND_URL+pathname,{method:'POST',body:payload,headers:{'Content-Type':'application/json'},redirect:'manual'}).catch(()=>null)
    if(!result||result.status>=500)return Response.json({error:'Server is waking up or busy. Please retry in a minute.'},{status:503})
    return new Response(result.body,{status:result.status,headers:result.headers})
  }
}
