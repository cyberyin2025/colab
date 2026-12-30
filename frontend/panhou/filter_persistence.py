"""
概念指数筛选条件持久化
"""
import sys
import os
import json
import uuid
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(os.path.dirname(current_dir))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)


class FilterPersistence:
    """筛选条件持久化管理"""
    
    def __init__(self):
        config_dir = os.path.join(src_dir, "..", "config")
        self.config_file = os.path.join(config_dir, "concept_filters.json")
        self._ensure_config_dir()
    
    def _ensure_config_dir(self):
        """确保配置目录存在"""
        config_dir = os.path.dirname(self.config_file)
        if not os.path.exists(config_dir):
            os.makedirs(config_dir)
    
    def _load_all_filters(self):
        """加载所有筛选条件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"加载筛选条件失败: {e}")
        return []
    
    def _save_all_filters(self, filters):
        """保存所有筛选条件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(filters, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存筛选条件失败: {e}")
    
    def save_filter(self, name, filter_criteria, is_recent=True):
        """保存筛选条件"""
        filter_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        
        filter_data = {
            "id": filter_id,
            "name": name,
            "filter_criteria": filter_criteria,
            "is_recent": is_recent,
            "used_at": now,
            "created_at": now
        }
        
        filters = self._load_all_filters()
        filters.append(filter_data)
        self._save_all_filters(filters)
        
        return filter_id
    
    def update_filter_used(self, filter_id):
        """更新筛选条件使用时间"""
        now = datetime.now().isoformat()
        filters = self._load_all_filters()
        
        for f in filters:
            if f['id'] == filter_id:
                f['used_at'] = now
                f['is_recent'] = True
                break
        
        self._save_all_filters(filters)
    
    def get_recent_filters(self, limit=10):
        """获取近期使用的筛选条件"""
        filters = self._load_all_filters()
        
        recent_filters = [f for f in filters if f.get('is_recent', True)]
        recent_filters.sort(key=lambda x: x.get('used_at', ''), reverse=True)
        
        results = []
        for f in recent_filters[:limit]:
            results.append({
                'id': f['id'],
                'name': f['name'],
                'criteria': f['filter_criteria'],
                'used_at': f.get('used_at')
            })
        
        return results
    
    def get_all_filters(self):
        """获取所有筛选条件"""
        filters = self._load_all_filters()
        filters.sort(key=lambda x: x.get('used_at', ''), reverse=True)
        
        results = []
        for f in filters:
            results.append({
                'id': f['id'],
                'name': f['name'],
                'criteria': f['filter_criteria'],
                'used_at': f.get('used_at'),
                'created_at': f.get('created_at')
            })
        
        return results
    
    def delete_filter(self, filter_id):
        """删除筛选条件"""
        filters = self._load_all_filters()
        filters = [f for f in filters if f['id'] != filter_id]
        self._save_all_filters(filters)
        return True
