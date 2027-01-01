#!/usr/bin/env python3

import base64
import datetime
import time
import uuid
import requests
import os
import csv

import waze_ref_pb2 as waze

ISRAEL_COORDINATES = [
    [33.394627725427384, 32.79753056823075, 34.69001770019532, 36.27204895019532],
    [32.970517754937156, 32.37054652510869, 34.58290100097657, 36.16493225097657],
    [32.513678453284, 31.910648507008453, 34.452438354492195, 36.034469604492195],
    [32.041119345469696, 31.434966177142343, 34.27734375000001, 35.85937500000001],
    [31.603543898629745, 30.994535847200826, 33.982772827148445, 35.564804077148445],
    [31.145686482685758, 30.533729624214832, 34.012985229492195, 35.595016479492195],
    [30.673796414232868, 30.058841660758542, 34.02603149414063, 35.60806274414063],
    [30.249427427175203, 29.631812634329865, 34.14550781250001, 35.72753906250001],
    [30.033282156922912, 29.414325653592105, 34.153060913085945, 35.735092163085945],
]


WAZE_RT_URL = "https://rt-xlb-il.waze.com/rtserver/distrib"
WAZE_APP_VERSION = "5.17.1.0"


def waze_post(session, endpoint, lines, **headers):
    headers = {"User-Agent": WAZE_APP_VERSION, "x-waze-network-version": "3", "Content-Type": "binary/octet-stream", **headers}
    r = session.post(f"{WAZE_RT_URL}/{endpoint}", data="\n".join(lines).encode(), headers=headers, timeout=30)
    r.raise_for_status()
    batch = waze.Batch()
    batch.ParseFromString(r.content)
    return batch.element


def waze_proto_line(**element):
    batch = waze.Batch(element=[waze.Element(**element)])
    return "ProtoBase64," + base64.b64encode(batch.SerializeToString()).decode()


def waze_client_info():
    return waze_proto_line(client_info=waze.ClientInfo(
        protocol=234, client_version=WAZE_APP_VERSION, locale="en", os_language_id="en",
        last_position=waze.Coordinate(lon_times1000000=34781000, lat_times1000000=32085300),
        manufacturer="Google", model="Pixel 8", os_version="15-SDK35",
        installation_id=str(uuid.uuid4()), session_uuid=str(uuid.uuid4()),
        device_type=waze.ANDROID_DEVICE, app_type=waze.WAZE, app_flavor=waze.ALPHA,
        display=[waze.Display(type=waze.Display.BUILT_IN, width=1080, height=2400)],
        current_time_millis=int(time.time() * 1000),
    ))


def waze_tiles(n=4):
    # waze thins out alerts for large map views, so query each region as an n x n grid
    for top, bottom, left, right in ISRAEL_COORDINATES:
        lat_step, lon_step = (top - bottom) / n, (right - left) / n
        for i in range(n):
            for j in range(n):
                yield top - i * lat_step, top - (i + 1) * lat_step, left + j * lon_step, left + (j + 1) * lon_step


def waze_login(session):
    # anonymous register + login: waze mints a throwaway account per register
    elements = waze_post(session, "static", [waze_client_info(), waze_proto_line(register=waze.Register())])
    creds = next((e.register_successful for e in elements if e.HasField("register_successful")), None)
    if not creds:
        raise RuntimeError("waze register failed (rate limited?)")
    login_request = waze.LoginRequest(reason=waze.LoginRequest.NORMAL, password_credential=waze.PasswordCredential(
        username=creds.username, password=creds.password))
    elements = waze_post(session, "login", [waze_client_info(), waze_proto_line(login_request=login_request)])
    login = next(e.login_response.login_success for e in elements if e.login_response.HasField("login_success"))
    uid = waze.UID(id=login.server_session_id, secret_key=login.secret_key)
    return base64.b64encode(uid.SerializeToString()).decode()


def get_police_coordinates_from_waze():
    session = requests.Session()
    uid = waze_login(session)
    # keyed by position: waze often reports the same spot under several alert uuids
    total_alerts = dict()

    for top, bottom, left, right in waze_tiles():
        bbox = ",".join(f"{v:.6f}" for v in [left, top, right, top, right, bottom, left, bottom])
        center = f"{(left + right) / 2:.6f},{(top + bottom) / 2:.6f}"
        elements = waze_post(session, "command", [
            "SeeMe,1,2,T,T,T,1,-1,1,7",
            f"Location,{center}",
            f"MapDisplayed,{bbox},{center},67186,{bbox}",
        ], uid=uid)

        for element in elements:
            alert = element.add_alert_action.realtime_alert
            if alert.alert_info.type != waze.POLICE:
                continue

            position = alert.alert_info.position
            total_alerts[(position.lat_times1000000, position.lon_times1000000)] = position

    return [dict(lat=lat / 1e6, long=lon / 1e6) for lat, lon in total_alerts]


def read_existing_coordinates(csv_file_path):
    if not os.path.exists(csv_file_path):
        return set()
    with open(csv_file_path, newline='') as csv_file:
        return {(float(row[1]), float(row[2])) for row in csv.reader(csv_file) if len(row) >= 3}


def main():
    locations = get_police_coordinates_from_waze()
    if not locations:
        print('no locations found')
        return

    now = datetime.datetime.utcnow()
    now_epoch_millis = int(now.timestamp() * 1000)
    file_name = f"{now.strftime('%Y-%m-%d')}.csv"
    data_dir_path = os.path.join(os.path.dirname(__file__), 'data')
    os.makedirs(data_dir_path, exist_ok=True)
    csv_file_path = os.path.join(data_dir_path, file_name)
    existing = read_existing_coordinates(csv_file_path)
    locations = [x for x in locations if (x['lat'], x['long']) not in existing]
    if not locations:
        print('no new locations')
        return

    with open(csv_file_path, "a", newline='') as csv_file:
        csv_writer = csv.writer(csv_file)
        for location in locations:
            csv_writer.writerow([now_epoch_millis, location['lat'], location['long']])


if __name__ == '__main__':
    main()
