import mysql.connector

DB_USER = "root"
DB_PASSWORD = "your_password"
DB_HOST = "localhost"
DB_NAME = "phishguard"

def get_db_connection():
    return mysql.connector.connect(
        user=DB_USER, password=DB_PASSWORD, host=DB_HOST, database=DB_NAME
    )

def select(q, params=None):
    con = get_db_connection()
    cur = con.cursor(dictionary=True)
    cur.execute(q, params or ())
    result = cur.fetchall()
    cur.close()
    con.close()
    return result

def insert(q, params=None):
    con = get_db_connection()
    cur = con.cursor()
    cur.execute(q, params or ())
    con.commit()
    last_id = cur.lastrowid
    cur.close()
    con.close()
    return last_id

def update(q, params=None):
    con = get_db_connection()
    cur = con.cursor()
    cur.execute(q, params or ())
    con.commit()
    rowcount = cur.rowcount
    cur.close()
    con.close()
    return rowcount

def delete(q, params=None):
    con = get_db_connection()
    cur = con.cursor()
    cur.execute(q, params or ())
    con.commit()
    rowcount = cur.rowcount
    cur.close()
    con.close()
    return rowcount
