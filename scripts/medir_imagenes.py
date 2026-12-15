"""Medir imágenes construidas, sin estimar ni mezclar tamaño comprimido."""
from pathlib import Path
import json,re,subprocess
B=Path(__file__).resolve().parent.parent
tags=['tas8-backend:single-stage','tas8-backend:multistage']
images=[]
for tag in tags:
    result=subprocess.run(['docker','image','inspect',tag],capture_output=True,text=True,check=True)
    info=json.loads(result.stdout)[0]
    compiler=subprocess.run(['docker','run','--rm','--entrypoint','python',tag,'-c',"import shutil; print(shutil.which('gcc') or 'no instalado')"],capture_output=True,text=True,check=True).stdout.strip()
    displayed=subprocess.run(['docker','image','ls','--format','{{json .}}',tag],capture_output=True,text=True,check=True)
    size=json.loads(displayed.stdout.strip())['Size']
    number,unit=re.fullmatch(r'([0-9.]+)(B|kB|MB|GB|TB)',size).groups()
    approx=float(number)*{'B':1,'kB':1000,'MB':1000000,'GB':1000000000,'TB':1000000000000}[unit]
    images.append({'imagen':tag,'tamano_mostrado':size,'bytes_aproximados':int(approx),'id':info['Id'],'usuario':info['Config']['User'],'gcc':compiler})
reduction=round((images[0]['bytes_aproximados']-images[1]['bytes_aproximados'])/images[0]['bytes_aproximados']*100,2)
assert reduction>0 and images[0]['gcc']!="no instalado" and images[1]['gcc']=="no instalado"
result={'medida':'docker image ls; valores redondeados que muestra este motor local','imagenes':images,'reduccion_porcentual_aproximada':reduction}
(B/'medicion_imagenes.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
