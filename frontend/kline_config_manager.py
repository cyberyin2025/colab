import json
import os
import configparser
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class MainChartConfig:
    indicators: List[str]


@dataclass
class SubChartConfig:
    id: int
    name: str
    indicator: str
    enabled: bool
    params: Dict[str, Any] = None


@dataclass
class ChartConfig:
    chart_id: str
    name: str
    main_chart: MainChartConfig
    sub_charts: List[SubChartConfig]
    base_height: int = 500
    sub_height_per: int = 180


@dataclass
class AvailableIndicator:
    code: str
    name: str
    type: str
    module: str
    enabled: bool
    params: Dict[str, Any] = None


@dataclass
class KlineConfig:
    charts: Dict[str, ChartConfig]
    available_indicators: List[AvailableIndicator]


class KlineConfigManager:
    def __init__(self, config_dir: str = None):
        if config_dir is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            config_dir = os.path.join(current_dir, "config")
        
        self.config_dir = config_dir
        self.config_file = os.path.join(config_dir, "kline_config.json")
        self.zbdsp_file = os.path.join(config_dir, "zbdsp_para.txt")
        self._ensure_config_exists()
    
    def _ensure_config_exists(self):
        if not os.path.exists(self.zbdsp_file):
            os.makedirs(os.path.dirname(self.zbdsp_file), exist_ok=True)
            self._write_default_zbdsp()
        
        if not os.path.exists(self.config_file):
            self._write_default_config()
    
    def _write_default_zbdsp(self):
        config = configparser.ConfigParser()
        
        config['MA5'] = {
            'name': 'MA5均线',
            'type': 'main',
            'module': '',
            'enabled': '1'
        }
        
        config['MA10'] = {
            'name': 'MA10均线',
            'type': 'main',
            'module': '',
            'enabled': '1'
        }
        
        config['MA20'] = {
            'name': 'MA20均线',
            'type': 'main',
            'module': '',
            'enabled': '1'
        }
        
        config['MA60'] = {
            'name': 'MA60均线',
            'type': 'main',
            'module': '',
            'enabled': '1'
        }
        
        config['MACD'] = {
            'name': 'MACD指标',
            'type': 'sub',
            'module': 'zb_mymacd_vis',
            'enabled': '1'
        }
        
        config['MYVOL'] = {
            'name': '成交量均线',
            'type': 'sub',
            'module': 'zb_myvol_vis',
            'enabled': '1'
        }
        
        config['MYMACD'] = {
            'name': 'MACD指标',
            'type': 'sub',
            'module': 'zb_mymacd_vis',
            'enabled': '1'
        }
        
        config['GBLW'] = {
            'name': '波动线',
            'type': 'sub',
            'module': 'zb_gblw_vis',
            'enabled': '1'
        }
        
        config['VOLPOS'] = {
            'name': 'VOL筹码线',
            'type': 'sub',
            'module': 'zb_volpos_vis',
            'enabled': '1'
        }
        
        config['MAT'] = {
            'name': '波动均线',
            'type': 'sub',
            'module': 'zb_mat_vis',
            'enabled': '1'
        }
        
        with open(self.zbdsp_file, 'w', encoding='utf-8') as f:
            config.write(f)
    
    def _write_default_config(self):
        default_config = {
            "charts": {
                "trading": {
                    "name": "量化交易系统",
                    "main_chart": {"indicators": ["MA5", "MA10"]},
                    "sub_charts": [
                        {"id": 1, "name": "MACD", "indicator": "MACD", "enabled": True},
                        {"id": 2, "name": "成交量", "indicator": "MYVOL", "enabled": True}
                    ],
                    "base_height": 500,
                    "sub_height_per": 180
                },
                "test_indicators": {
                    "name": "主副图指标测试",
                    "main_chart": {"indicators": ["MA5", "MA10"]},
                    "sub_charts": [
                        {"id": 1, "name": "MACD", "indicator": "MACD", "enabled": True},
                        {"id": 2, "name": "成交量", "indicator": "MYVOL", "enabled": True}
                    ],
                    "base_height": 500,
                    "sub_height_per": 180
                }
            }
        }
        
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, ensure_ascii=False, indent=2)
    
    def _load_zbdsp_indicators(self) -> List[AvailableIndicator]:
        indicators = []
        config = configparser.ConfigParser()
        config.read(self.zbdsp_file, encoding='utf-8')
        
        for section in config.sections():
            code = section
            name = config.get(section, 'name', fallback=code)
            ind_type = config.get(section, 'type', fallback='sub')
            module = config.get(section, 'module', fallback='')
            enabled = config.get(section, 'enabled', fallback='1') == '1'
            
            indicator = AvailableIndicator(
                code=code,
                name=name,
                type=ind_type,
                module=module,
                enabled=enabled,
                params={}
            )
            indicators.append(indicator)
        
        return indicators
    
    def _save_zbdsp_indicators(self, indicators: List[AvailableIndicator]):
        config = configparser.ConfigParser()
        
        for ind in indicators:
            config[ind.code] = {
                'name': ind.name,
                'type': ind.type,
                'module': ind.module,
                'enabled': '1' if ind.enabled else '0'
            }
        
        with open(self.zbdsp_file, 'w', encoding='utf-8') as f:
            config.write(f)
    
    def _load_chart_config(self) -> Dict:
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            self._write_default_config()
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
    
    def _save_chart_config(self, data: Dict):
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def get_all_available_indicators(self) -> List[AvailableIndicator]:
        return self._load_zbdsp_indicators()
    
    def get_available_main_indicators(self) -> List[AvailableIndicator]:
        return [ind for ind in self._load_zbdsp_indicators() if ind.type == 'main' and ind.enabled]
    
    def get_available_sub_indicators(self) -> List[AvailableIndicator]:
        return [ind for ind in self._load_zbdsp_indicators() if ind.type == 'sub' and ind.enabled]
    
    def get_chart_config(self, chart_id: str) -> Optional[ChartConfig]:
        data = self._load_chart_config()
        chart_data = data.get("charts", {}).get(chart_id)
        
        if not chart_data:
            return None
        
        main_chart = MainChartConfig(
            indicators=chart_data.get("main_chart", {}).get("indicators", [])
        )
        
        sub_charts = []
        for sub_data in chart_data.get("sub_charts", []):
            sub_charts.append(SubChartConfig(
                id=sub_data.get("id", 0),
                name=sub_data.get("name", ""),
                indicator=sub_data.get("indicator", ""),
                enabled=sub_data.get("enabled", True),
                params=sub_data.get("params", {})
            ))
        
        return ChartConfig(
            chart_id=chart_id,
            name=chart_data.get("name", ""),
            main_chart=main_chart,
            sub_charts=sub_charts,
            base_height=chart_data.get("base_height", 500),
            sub_height_per=chart_data.get("sub_height_per", 180)
        )
    
    def get_config(self):
        """获取完整配置对象（兼容性方法）"""
        data = self._load_chart_config()
        
        charts = {}
        for chart_id, chart_data in data.get("charts", {}).items():
            main_chart = MainChartConfig(
                indicators=chart_data.get("main_chart", {}).get("indicators", [])
            )
            
            sub_charts = []
            for sub_data in chart_data.get("sub_charts", []):
                sub_charts.append(SubChartConfig(
                    id=sub_data.get("id", 0),
                    name=sub_data.get("name", ""),
                    indicator=sub_data.get("indicator", ""),
                    enabled=sub_data.get("enabled", True),
                    params=sub_data.get("params", {})
                ))
            
            charts[chart_id] = ChartConfig(
                chart_id=chart_id,
                name=chart_data.get("name", ""),
                main_chart=main_chart,
                sub_charts=sub_charts,
                base_height=chart_data.get("base_height", 500),
                sub_height_per=chart_data.get("sub_height_per", 180)
            )
        
        return type('obj', (object,), {
            'charts': charts,
            'available_indicators': self._load_zbdsp_indicators()
        })
    
    def save_chart_config(self, chart_id: str, chart_config: ChartConfig):
        data = self._load_chart_config()
        
        data["charts"][chart_id] = {
            "name": chart_config.name,
            "main_chart": {
                "indicators": chart_config.main_chart.indicators
            },
            "sub_charts": [
                {
                    "id": sc.id,
                    "name": sc.name,
                    "indicator": sc.indicator,
                    "enabled": sc.enabled,
                    "params": sc.params or {}
                }
                for sc in chart_config.sub_charts
            ],
            "base_height": chart_config.base_height,
            "sub_height_per": chart_config.sub_height_per
        }
        
        self._save_chart_config(data)
    
    def update_indicator_enabled(self, indicator_code: str, enabled: bool):
        indicators = self._load_zbdsp_indicators()
        for ind in indicators:
            if ind.code == indicator_code:
                ind.enabled = enabled
        self._save_zbdsp_indicators(indicators)
    
    def reset_to_default(self):
        self._write_default_zbdsp()
        self._write_default_config()
    
    def get_next_sub_chart_id(self, chart_id: str) -> int:
        chart_config = self.get_chart_config(chart_id)
        if not chart_config or not chart_config.sub_charts:
            return 1
        return max(sc.id for sc in chart_config.sub_charts) + 1
    
    def add_sub_chart(self, chart_id: str, name: str, indicator: str) -> bool:
        chart_config = self.get_chart_config(chart_id)
        if not chart_config:
            return False
        
        if len(chart_config.sub_charts) >= 5:
            return False
        
        next_id = self.get_next_sub_chart_id(chart_id)
        new_sub_chart = SubChartConfig(
            id=next_id,
            name=name,
            indicator=indicator,
            enabled=True
        )
        chart_config.sub_charts.append(new_sub_chart)
        self.save_chart_config(chart_id, chart_config)
        return True
    
    def remove_sub_chart(self, chart_id: str, sub_chart_id: int) -> bool:
        chart_config = self.get_chart_config(chart_id)
        if not chart_config:
            return False
        
        chart_config.sub_charts = [
            sc for sc in chart_config.sub_charts if sc.id != sub_chart_id
        ]
        self.save_chart_config(chart_id, chart_config)
        return True
    
    def move_sub_chart_up(self, chart_id: str, sub_chart_id: int) -> bool:
        chart_config = self.get_chart_config(chart_id)
        if not chart_config:
            return False
        
        idx = None
        for i, sc in enumerate(chart_config.sub_charts):
            if sc.id == sub_chart_id:
                idx = i
                break
        
        if idx is None or idx == 0:
            return False
        
        chart_config.sub_charts[idx], chart_config.sub_charts[idx - 1] = \
            chart_config.sub_charts[idx - 1], chart_config.sub_charts[idx]
        
        self.save_chart_config(chart_id, chart_config)
        return True
    
    def move_sub_chart_down(self, chart_id: str, sub_chart_id: int) -> bool:
        chart_config = self.get_chart_config(chart_id)
        if not chart_config:
            return False
        
        idx = None
        for i, sc in enumerate(chart_config.sub_charts):
            if sc.id == sub_chart_id:
                idx = i
                break
        
        if idx is None or idx == len(chart_config.sub_charts) - 1:
            return False
        
        chart_config.sub_charts[idx], chart_config.sub_charts[idx + 1] = \
            chart_config.sub_charts[idx + 1], chart_config.sub_charts[idx]
        
        self.save_chart_config(chart_id, chart_config)
        return True
