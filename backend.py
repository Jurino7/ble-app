import asyncio
from fastapi import FastAPI, WebSocket
from fastapi.responses import JSONResponse, FileResponse
import uvicorn
from bleak import BleakScanner, BleakClient
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Allow requests from any origin (for development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # or ["http://localhost:3000"] if you serve frontend there
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles
import webbrowser
import os
import sys

def resource_path(relative_path):
    """Get absolute path to resource (works for dev and PyInstaller)"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(__file__), relative_path)

app.mount("/app", StaticFiles(directory=resource_path("."), html=True), name="index")

connected_client = None

# ---- REST endpoint: scan for BLE devices ----
@app.get("/scan")
async def scan_devices():
    devices = await BleakScanner.discover()
    filtered = [d for d in devices if d.name]
    return JSONResponse([{"name": d.name, "address": d.address} for d in filtered])

# ---- REST endpoint: connect to a device ----
@app.post("/connect/{address}")
async def connect_device(address: str):
    global connected_client
    connected_client = BleakClient(address)
    await connected_client.connect()
    return {"status": "connected", "address": address}


# ---- WebSocket endpoint: stream live data ----
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    if not connected_client:
        await websocket.send_text("No device connected")
        await websocket.close()
        return

    HR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

    def handle_data(sender: int, data: bytearray):
        hr_value = data[1]  # very simplified extraction
        asyncio.create_task(websocket.send_json({"heart_rate": hr_value}))

    await connected_client.start_notify(HR_UUID, handle_data)

    try:
        while True:
            await websocket.receive_text()  # keep connection alive
    except:
        await connected_client.stop_notify(HR_UUID)
        await websocket.close()

@app.get("/")
async def read_index():
    return FileResponse(resource_path("index.html"))


if __name__ == "__main__":
    # open browser automatically
    webbrowser.open("http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)

