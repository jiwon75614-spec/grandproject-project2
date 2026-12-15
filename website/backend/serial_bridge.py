"""Read the same state API as the website and send newline-delimited JSON to Uno."""
import argparse,json,time
def main():
    import requests,serial
    p=argparse.ArgumentParser();p.add_argument('--port',required=True);p.add_argument('--api',default='http://127.0.0.1:8000');args=p.parse_args()
    with serial.Serial(args.port,115200,timeout=.1) as arduino:
        time.sleep(2)
        while True:
            try:
                data=requests.get(args.api.rstrip('/')+'/api/animals',timeout=5).json()
                for a in data['animals']:
                    if a['core']:arduino.write((json.dumps({'id':a['animal_id'],'state':a['visibility']})+'\n').encode())
            except Exception:
                for key in ['african_porcupine','japanese_macaque','rock_hyrax']:arduino.write((json.dumps({'id':key,'state':'UNKNOWN'})+'\n').encode())
            time.sleep(3)
if __name__=='__main__':main()
