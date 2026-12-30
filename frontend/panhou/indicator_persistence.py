"""
指标数据持久化服务
"""
import sys
import os
import duckdb
import pandas as pd
from typing import Optional

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from shared.tdxdata.db_config import get_db_path


class IndicatorPersistence:
    """指标数据持久化服务"""
    
    def __init__(self):
        self.db_path = get_db_path()
        self._init_tables()
    
    def _init_tables(self):
        """初始化所有指标表"""
        with duckdb.connect(self.db_path) as conn:
            self._init_mat_table(conn)
            self._init_volpos_table(conn)
            self._init_gblw_table(conn)
            self._init_myvol_table(conn)
            self._init_mymacd_table(conn)
    
    def _init_mat_table(self, conn):
        """初始化MAT指标表"""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS indicator_mat (
                id BIGINT PRIMARY KEY,
                code VARCHAR NOT NULL,
                datetime DATE NOT NULL,
                period INTEGER NOT NULL,
                mat4 DOUBLE,
                ma2 DOUBLE,
                ma3 DOUBLE,
                ma4 DOUBLE,
                ma5 DOUBLE,
                ma6 DOUBLE,
                ma7 DOUBLE,
                ma8 DOUBLE,
                fcma2 DOUBLE,
                fcma3 DOUBLE,
                fcma4 DOUBLE,
                fcma5 DOUBLE,
                fcma6 DOUBLE,
                fcma7 DOUBLE,
                fcma8 DOUBLE,
                sumvalid INTEGER
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_mat_code_date 
            ON indicator_mat (code, datetime, period)
        """)
    
    def _init_volpos_table(self, conn):
        """初始化volPOS指标表"""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS indicator_volpos (
                id BIGINT PRIMARY KEY,
                code VARCHAR NOT NULL,
                datetime DATE NOT NULL,
                period INTEGER NOT NULL,
                hi DOUBLE,
                lo DOUBLE,
                bvlevel DOUBLE,
                bvsumrate DOUBLE
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_volpos_code_date 
            ON indicator_volpos (code, datetime, period)
        """)
    
    def _init_gblw_table(self, conn):
        """初始化GBLW指标表"""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS indicator_gblw (
                id BIGINT PRIMARY KEY,
                code VARCHAR NOT NULL,
                datetime DATE NOT NULL,
                period INTEGER NOT NULL,
                MAFC2 DOUBLE,
                MAFC3 DOUBLE,
                MAFC4 DOUBLE,
                MAFC5 DOUBLE,
                MAFC6 DOUBLE,
                MAFC7 DOUBLE,
                MAFC8 DOUBLE,
                SUMFC DOUBLE,
                SUMFCGROW INTEGER,
                SUMDIR DOUBLE,
                SUMTYPE INTEGER,
                SUMBENCH1 DOUBLE,
                SUMBENCH2 DOUBLE,
                SUMBENCH3 DOUBLE,
                SUMBENCH4 DOUBLE
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_gblw_code_date 
            ON indicator_gblw (code, datetime, period)
        """)
    
    def _init_myvol_table(self, conn):
        """初始化MYVOL指标表"""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS indicator_myvol (
                id BIGINT PRIMARY KEY,
                code VARCHAR NOT NULL,
                datetime DATE NOT NULL,
                period INTEGER NOT NULL,
                vvol DOUBLE,
                vol5 DOUBLE,
                vol60 DOUBLE
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_myvol_code_date 
            ON indicator_myvol (code, datetime, period)
        """)
    
    def _init_mymacd_table(self, conn):
        """初始化MYMACD指标表"""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS indicator_mymacd (
                id BIGINT PRIMARY KEY,
                code VARCHAR NOT NULL,
                datetime DATE NOT NULL,
                period INTEGER NOT NULL,
                dif DOUBLE,
                dea DOUBLE,
                macd DOUBLE,
                signal INTEGER
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_mymacd_code_date 
            ON indicator_mymacd (code, datetime, period)
        """)
    
    def _get_next_id(self, conn, table_name: str) -> int:
        """获取下一个ID"""
        try:
            result = conn.execute(f"SELECT MAX(id) FROM {table_name}").fetchone()
            if result and result[0] is not None:
                return result[0] + 1
            return 1
        except:
            return 1
    
    def save_mat_indicators(self, df: pd.DataFrame):
        """保存MAT指标数据"""
        with duckdb.connect(self.db_path) as conn:
            for _, row in df.iterrows():
                next_id = self._get_next_id(conn, 'indicator_mat')
                
                # 先尝试删除已存在的数据
                conn.execute("""
                    DELETE FROM indicator_mat 
                    WHERE code = ? AND datetime = ? AND period = ?
                """, [row['code'], row['datetime'], row['period']])
                
                # 插入新数据
                conn.execute("""
                    INSERT INTO indicator_mat 
                    (id, code, datetime, period, mat4, ma2, ma3, ma4, ma5, ma6, ma7, ma8,
                     fcma2, fcma3, fcma4, fcma5, fcma6, fcma7, fcma8, sumvalid)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    next_id,
                    row.get('code'),
                    row.get('datetime'),
                    row.get('period'),
                    row.get('mat4'),
                    row.get('ma2'),
                    row.get('ma3'),
                    row.get('ma4'),
                    row.get('ma5'),
                    row.get('ma6'),
                    row.get('ma7'),
                    row.get('ma8'),
                    row.get('fcma2'),
                    row.get('fcma3'),
                    row.get('fcma4'),
                    row.get('fcma5'),
                    row.get('fcma6'),
                    row.get('fcma7'),
                    row.get('fcma8'),
                    row.get('sumvalid')
                ])
    
    def save_volpos_indicators(self, df: pd.DataFrame):
        """保存volPOS指标数据"""
        with duckdb.connect(self.db_path) as conn:
            for _, row in df.iterrows():
                next_id = self._get_next_id(conn, 'indicator_volpos')
                
                conn.execute("""
                    DELETE FROM indicator_volpos 
                    WHERE code = ? AND datetime = ? AND period = ?
                """, [row['code'], row['datetime'], row['period']])
                
                conn.execute("""
                    INSERT INTO indicator_volpos 
                    (id, code, datetime, period, hi, lo, bvlevel, bvsumrate)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    next_id,
                    row.get('code'),
                    row.get('datetime'),
                    row.get('period'),
                    row.get('hi'),
                    row.get('lo'),
                    row.get('bvlevel'),
                    row.get('bvsumrate')
                ])
    
    def save_gblw_indicators(self, df: pd.DataFrame):
        """保存GBLW指标数据"""
        with duckdb.connect(self.db_path) as conn:
            for _, row in df.iterrows():
                next_id = self._get_next_id(conn, 'indicator_gblw')
                
                conn.execute("""
                    DELETE FROM indicator_gblw 
                    WHERE code = ? AND datetime = ? AND period = ?
                """, [row['code'], row['datetime'], row['period']])
                
                conn.execute("""
                    INSERT INTO indicator_gblw 
                    (id, code, datetime, period, MAFC2, MAFC3, MAFC4, MAFC5, MAFC6, MAFC7, MAFC8,
                     SUMFC, SUMFCGROW, SUMDIR, SUMTYPE, SUMBENCH1, SUMBENCH2, SUMBENCH3, SUMBENCH4)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    next_id,
                    row.get('code'),
                    row.get('datetime'),
                    row.get('period'),
                    row.get('MAFC2'),
                    row.get('MAFC3'),
                    row.get('MAFC4'),
                    row.get('MAFC5'),
                    row.get('MAFC6'),
                    row.get('MAFC7'),
                    row.get('MAFC8'),
                    row.get('SUMFC'),
                    row.get('SUMFCGROW'),
                    row.get('SUMDIR'),
                    row.get('SUMTYPE'),
                    row.get('SUMBENCH1'),
                    row.get('SUMBENCH2'),
                    row.get('SUMBENCH3'),
                    row.get('SUMBENCH4')
                ])
    
    def save_myvol_indicators(self, df: pd.DataFrame):
        """保存MYVOL指标数据"""
        with duckdb.connect(self.db_path) as conn:
            for _, row in df.iterrows():
                next_id = self._get_next_id(conn, 'indicator_myvol')
                
                conn.execute("""
                    DELETE FROM indicator_myvol 
                    WHERE code = ? AND datetime = ? AND period = ?
                """, [row['code'], row['datetime'], row['period']])
                
                conn.execute("""
                    INSERT INTO indicator_myvol 
                    (id, code, datetime, period, vvol, vol5, vol60)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, [
                    next_id,
                    row.get('code'),
                    row.get('datetime'),
                    row.get('period'),
                    row.get('vvol'),
                    row.get('vol5'),
                    row.get('vol60')
                ])
    
    def save_mymacd_indicators(self, df: pd.DataFrame):
        """保存MYMACD指标数据"""
        with duckdb.connect(self.db_path) as conn:
            for _, row in df.iterrows():
                next_id = self._get_next_id(conn, 'indicator_mymacd')
                
                conn.execute("""
                    DELETE FROM indicator_mymacd 
                    WHERE code = ? AND datetime = ? AND period = ?
                """, [row['code'], row['datetime'], row['period']])
                
                conn.execute("""
                    INSERT INTO indicator_mymacd 
                    (id, code, datetime, period, dif, dea, macd, signal)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    next_id,
                    row.get('code'),
                    row.get('datetime'),
                    row.get('period'),
                    row.get('dif'),
                    row.get('dea'),
                    row.get('macd'),
                    row.get('signal')
                ])
    
    def save_mat_indicators_batch(self, df: pd.DataFrame, conn=None):
        """批量保存MAT指标数据"""
        if len(df) == 0:
            return
        
        should_close = False
        if conn is None:
            conn = duckdb.connect(self.db_path)
            should_close = True
        
        try:
            conn.register('df_mat_batch', df)
            conn.execute("""
                DELETE FROM indicator_mat 
                WHERE (code, datetime, period) IN (
                    SELECT code, datetime, period FROM df_mat_batch
                )
            """)
            conn.execute("""
                INSERT INTO indicator_mat 
                (id, code, datetime, period, mat4, ma2, ma3, ma4, ma5, ma6, ma7, ma8,
                 fcma2, fcma3, fcma4, fcma5, fcma6, fcma7, fcma8, sumvalid)
                SELECT 
                    (SELECT COALESCE(MAX(id), 0) FROM indicator_mat) + ROW_NUMBER() OVER () as id,
                    code, datetime, period, mat4, ma2, ma3, ma4, ma5, ma6, ma7, ma8,
                    fcma2, fcma3, fcma4, fcma5, fcma6, fcma7, fcma8, sumvalid
                FROM df_mat_batch
            """)
        finally:
            if should_close:
                conn.close()
    
    def save_volpos_indicators_batch(self, df: pd.DataFrame, conn=None):
        """批量保存volPOS指标数据"""
        if len(df) == 0:
            return
        
        should_close = False
        if conn is None:
            conn = duckdb.connect(self.db_path)
            should_close = True
        
        try:
            conn.register('df_volpos_batch', df)
            conn.execute("""
                DELETE FROM indicator_volpos 
                WHERE (code, datetime, period) IN (
                    SELECT code, datetime, period FROM df_volpos_batch
                )
            """)
            conn.execute("""
                INSERT INTO indicator_volpos 
                (id, code, datetime, period, hi, lo, bvlevel, bvsumrate)
                SELECT 
                    (SELECT COALESCE(MAX(id), 0) FROM indicator_volpos) + ROW_NUMBER() OVER () as id,
                    code, datetime, period, hi, lo, bvlevel, bvsumrate
                FROM df_volpos_batch
            """)
        finally:
            if should_close:
                conn.close()
    
    def save_gblw_indicators_batch(self, df: pd.DataFrame, conn=None):
        """批量保存GBLW指标数据"""
        if len(df) == 0:
            return
        
        should_close = False
        if conn is None:
            conn = duckdb.connect(self.db_path)
            should_close = True
        
        try:
            conn.register('df_gblw_batch', df)
            conn.execute("""
                DELETE FROM indicator_gblw 
                WHERE (code, datetime, period) IN (
                    SELECT code, datetime, period FROM df_gblw_batch
                )
            """)
            conn.execute("""
                INSERT INTO indicator_gblw 
                (id, code, datetime, period, MAFC2, MAFC3, MAFC4, MAFC5, MAFC6, MAFC7, MAFC8,
                 SUMFC, SUMFCGROW, SUMDIR, SUMTYPE, SUMBENCH1, SUMBENCH2, SUMBENCH3, SUMBENCH4)
                SELECT 
                    (SELECT COALESCE(MAX(id), 0) FROM indicator_gblw) + ROW_NUMBER() OVER () as id,
                    code, datetime, period, MAFC2, MAFC3, MAFC4, MAFC5, MAFC6, MAFC7, MAFC8,
                    SUMFC, SUMFCGROW, SUMDIR, SUMTYPE, SUMBENCH1, SUMBENCH2, SUMBENCH3, SUMBENCH4
                FROM df_gblw_batch
            """)
        finally:
            if should_close:
                conn.close()
    
    def save_myvol_indicators_batch(self, df: pd.DataFrame, conn=None):
        """批量保存MYVOL指标数据"""
        if len(df) == 0:
            return
        
        should_close = False
        if conn is None:
            conn = duckdb.connect(self.db_path)
            should_close = True
        
        try:
            conn.register('df_myvol_batch', df)
            conn.execute("""
                DELETE FROM indicator_myvol 
                WHERE (code, datetime, period) IN (
                    SELECT code, datetime, period FROM df_myvol_batch
                )
            """)
            conn.execute("""
                INSERT INTO indicator_myvol 
                (id, code, datetime, period, vvol, vol5, vol60)
                SELECT 
                    (SELECT COALESCE(MAX(id), 0) FROM indicator_myvol) + ROW_NUMBER() OVER () as id,
                    code, datetime, period, vvol, vol5, vol60
                FROM df_myvol_batch
            """)
        finally:
            if should_close:
                conn.close()
    
    def save_mymacd_indicators_batch(self, df: pd.DataFrame, conn=None):
        """批量保存MYMACD指标数据"""
        if len(df) == 0:
            return
        
        should_close = False
        if conn is None:
            conn = duckdb.connect(self.db_path)
            should_close = True
        
        try:
            conn.register('df_mymacd_batch', df)
            conn.execute("""
                DELETE FROM indicator_mymacd 
                WHERE (code, datetime, period) IN (
                    SELECT code, datetime, period FROM df_mymacd_batch
                )
            """)
            conn.execute("""
                INSERT INTO indicator_mymacd 
                (id, code, datetime, period, dif, dea, macd, signal)
                SELECT 
                    (SELECT COALESCE(MAX(id), 0) FROM indicator_mymacd) + ROW_NUMBER() OVER () as id,
                    code, datetime, period, dif, dea, macd, signal
                FROM df_mymacd_batch
            """)
        finally:
            if should_close:
                conn.close()
    
    def get_mat_indicator(self, code: str, datetime, period: int = 5) -> Optional[pd.Series]:
        """获取MAT指标数据"""
        with duckdb.connect(self.db_path) as conn:
            df = conn.execute("""
                SELECT * FROM indicator_mat 
                WHERE code = ? AND datetime = ? AND period = ?
            """, [code, datetime, period]).df()
            if len(df) > 0:
                return df.iloc[0]
        return None
    
    def get_volpos_indicator(self, code: str, datetime, period: int = 5) -> Optional[pd.Series]:
        """获取volPOS指标数据"""
        with duckdb.connect(self.db_path) as conn:
            df = conn.execute("""
                SELECT * FROM indicator_volpos 
                WHERE code = ? AND datetime = ? AND period = ?
            """, [code, datetime, period]).df()
            if len(df) > 0:
                return df.iloc[0]
        return None
    
    def get_gblw_indicator(self, code: str, datetime, period: int = 5) -> Optional[pd.Series]:
        """获取GBLW指标数据"""
        with duckdb.connect(self.db_path) as conn:
            df = conn.execute("""
                SELECT * FROM indicator_gblw 
                WHERE code = ? AND datetime = ? AND period = ?
            """, [code, datetime, period]).df()
            if len(df) > 0:
                return df.iloc[0]
        return None
    
    def get_myvol_indicator(self, code: str, datetime, period: int = 5) -> Optional[pd.Series]:
        """获取MYVOL指标数据"""
        with duckdb.connect(self.db_path) as conn:
            df = conn.execute("""
                SELECT * FROM indicator_myvol 
                WHERE code = ? AND datetime = ? AND period = ?
            """, [code, datetime, period]).df()
            if len(df) > 0:
                return df.iloc[0]
        return None
    
    def get_mymacd_indicator(self, code: str, datetime, period: int = 5) -> Optional[pd.Series]:
        """获取MYMACD指标数据"""
        with duckdb.connect(self.db_path) as conn:
            df = conn.execute("""
                SELECT * FROM indicator_mymacd 
                WHERE code = ? AND datetime = ? AND period = ?
            """, [code, datetime, period]).df()
            if len(df) > 0:
                return df.iloc[0]
        return None
    
    def get_mat_indicators_batch(self, codes: list, datetime, period: int = 5) -> pd.DataFrame:
        """批量获取MAT指标数据"""
        with duckdb.connect(self.db_path) as conn:
            placeholders = ','.join(['?' for _ in codes])
            df = conn.execute(f"""
                SELECT * FROM indicator_mat 
                WHERE code IN ({placeholders}) AND datetime = ? AND period = ?
            """, codes + [datetime, period]).df()
            return df
    
    def get_volpos_indicators_batch(self, codes: list, datetime, period: int = 5) -> pd.DataFrame:
        """批量获取volPOS指标数据"""
        with duckdb.connect(self.db_path) as conn:
            placeholders = ','.join(['?' for _ in codes])
            df = conn.execute(f"""
                SELECT * FROM indicator_volpos 
                WHERE code IN ({placeholders}) AND datetime = ? AND period = ?
            """, codes + [datetime, period]).df()
            return df
    
    def get_gblw_indicators_batch(self, codes: list, datetime, period: int = 5) -> pd.DataFrame:
        """批量获取GBLW指标数据"""
        with duckdb.connect(self.db_path) as conn:
            placeholders = ','.join(['?' for _ in codes])
            df = conn.execute(f"""
                SELECT * FROM indicator_gblw 
                WHERE code IN ({placeholders}) AND datetime = ? AND period = ?
            """, codes + [datetime, period]).df()
            return df
    
    def get_myvol_indicators_batch(self, codes: list, datetime, period: int = 5) -> pd.DataFrame:
        """批量获取MYVOL指标数据"""
        with duckdb.connect(self.db_path) as conn:
            placeholders = ','.join(['?' for _ in codes])
            df = conn.execute(f"""
                SELECT * FROM indicator_myvol 
                WHERE code IN ({placeholders}) AND datetime = ? AND period = ?
            """, codes + [datetime, period]).df()
            return df
    
    def get_mymacd_indicators_batch(self, codes: list, datetime, period: int = 5) -> pd.DataFrame:
        """批量获取MYMACD指标数据"""
        with duckdb.connect(self.db_path) as conn:
            placeholders = ','.join(['?' for _ in codes])
            df = conn.execute(f"""
                SELECT * FROM indicator_mymacd 
                WHERE code IN ({placeholders}) AND datetime = ? AND period = ?
            """, codes + [datetime, period]).df()
            return df
