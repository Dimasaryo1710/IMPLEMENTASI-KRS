"""Compatibility launcher: python krs.py starts the same application as app.py."""
import argparse
import os


def main():
    parser = argparse.ArgumentParser(description='Modul KRS Minggu 5–6. Buka /docs setelah server aktif.')
    parser.add_argument('--serve', action='store_true', help='Menjalankan API (juga merupakan default).')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', default=os.getenv('KRS_DB_PATH', 'krs.db'))
    parser.add_argument('--semester', type=int, default=int(os.getenv('KRS_SEMESTER', '3')))
    args = parser.parse_args()
    import uvicorn
    from app import create_app
    uvicorn.run(create_app(args.db, args.semester), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
