# Waze Police Coordinates Scraper

A Python script that extracts police coordinates from Waze's realtime server within specified regions in Israel.

## Prerequisites

- Python 3
- Required Python packages can be installed using:

    ```bash
    pip install -r requirements.txt
    ```

## Usage

1. Clone the repository:

    ```bash
    git clone https://github.com/jossef/waze-police.git
    ```

2. Navigate to the project directory:

    ```bash
    cd waze-police
    ```

3. Run the script:

    ```bash
    python main.py
    ```

## Description

The script fetches police coordinates from Waze's realtime server (`rt-xlb-il.waze.com`, the protocol the Waze mobile app speaks) within predefined regions in Israel. It registers an anonymous throwaway session (no account or API key needed), queries each region as a grid of smaller tiles (Waze thins out alerts for large map views), and keeps alerts of type "POLICE".

The wire-format schema is in `waze_ref.proto` (credit to https://github.com/nicglazkov/highway-radar-sabre-plus, MIT); `waze_ref_pb2.py` is generated from it with `python -m grpc_tools.protoc -I. --python_out=. waze_ref.proto`.

The coordinates are then stored in CSV files under the `data` directory, with each row containing the timestamp, latitude, and longitude of the police alert.

## Configuration

Modify the `ISRAEL_COORDINATES` list in the script to adjust the geographic regions for which you want to fetch police coordinates.

## License

This project is licensed under the MIT License