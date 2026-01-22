import json

# 共用信息字段定义
COMMON_INFO_KEYS = [
    "公司名称", "系统名称", "子系统名称", "部件名称", "部件编号",
    "部件类型", "设备名称", "设备类型", "设备编号", "故障等级",
]

# 故障等级优先级映射
LEVEL_PRIORITY = {"轻微故障": 1, "较严重": 2, "严重故障": 3}

# 分组并构建每条记录的扁平视图
def build_flattened_records(records):
    from collections import defaultdict

    # 按 busNo 分组
    grouped = defaultdict(list)
    for rec in records:
        grouped[rec["busNo"]].append(rec)

    # 构建每条记录的扁平视图
    record_list = []
    for bus_no, recs in grouped.items():
        flat = {}
        for r in recs:
            key = r.get("columnKey")
            val = r.get("columnVal", "")
            flat[key] = val
        flat["busNo"] = bus_no
        record_list.append(flat)

    return record_list

# 数据记录过滤：根据数据集ID、模型名称、处理状态、开始时间、结束时间等可选字段进行过滤
def filter_records(data_items, data_set_id, model_name=None, deal_sta=None, undeal_sta=None, start_time=None, end_time=None):
    filtered = []
    for item in data_items:
        if data_set_id is not None and item.get("dataSetId") != data_set_id:
            continue
        if model_name is not None and str(model_name).strip() != "":
            if item.get("模型名称") != model_name:
                continue
        if deal_sta is not None and str(deal_sta).strip() != "":
            if item.get("处理状态") != deal_sta:
                continue
        if undeal_sta is not None and str(undeal_sta).strip() != "":
            if item.get("处理状态") != undeal_sta:
                continue
        if start_time is not None and str(start_time).strip() != "":
            if item.get("开始时间", "") < start_time:
                continue
        if end_time is not None and str(end_time).strip() != "":
            if item.get("结束时间", "") > end_time:
                continue
        
        filtered.append(item)
    return filtered

# 提取公共信息
def extract_common_info(records, info_keys):
    """提取公共信息 - 优化版"""
    common_info = {key: "" for key in info_keys}
    
    for rec in records:
        # 只更新尚未填充的字段
        for key in info_keys:
            if not common_info[key] and key in rec and rec[key]:
                common_info[key] = rec[key]
        
        # 提前退出条件优化
        if all(common_info.values()):
            break
    
    return common_info

# 计算最高故障等级优先级值
def determine_fault_level(records, level_priority):
    """单次遍历计算故障等级及相关的业务主键列表。

    返回值：三元组 (fault_level, worst_bus_no_list, all_bus_nos_list)
    - fault_level: 字符串，代表第一个出现且具有最高优先级的故障等级；若无则返回空字符串。
    - worst_bus_no_list: 列表，包含所有其故障等级优先级等于最高优先级的 `busNo`。
    - all_bus_nos_list: 列表，包含所有记录中存在非空 `故障等级` 的 `busNo`（用于统计/回溯）。

    设计说明：为提高效率，函数仅对 records 做一次迭代（单次扫描），在遍历过程中维护：
      - 当前最高优先级 `highest_priority`，
      - 对应的第一个最高优先级的 `fault_level`，
      - 满足最高优先级的 `worst_bus_no` 列表，
      - 以及所有包含故障等级的 `all_bus_nos`。

    该实现避免了多次遍历和额外的临时集合构造，提高在大数据量下的性能。
    """

    highest_priority = 0              # 当前发现的最高优先级数值
    highest_priority_name = ""        # 最高优先级对应的故障等级名称
    worst_bus_no = []                 # 存放所有达到最高优先级的 busNo
    all_bus_nos = []                  # 存放所有含有故障等级的 busNo

    for rec in records:
        # 从记录中读取故障等级（可能为空）
        level = rec.get("故障等级", "")
        if level:
            # 若该记录含有故障等级，则记录其 busNo 到 all_bus_nos
            all_bus_nos.append(rec.get("busNo"))

        # 查表得到该故障等级对应的优先级（缺省为 0）
        priority = level_priority.get(level, 0)

        if priority > highest_priority:
            # 发现更高优先级：更新 highest_priority，设置 highest_priority_name，重置 worst_bus_no
            highest_priority = priority
            highest_priority_name = level
            worst_bus_no = [rec.get("busNo")]
        elif priority == highest_priority and priority > 0:
            # 遇到同样的最高优先级，追加当前 busNo
            worst_bus_no.append(rec.get("busNo"))

    return highest_priority_name, worst_bus_no, all_bus_nos


# 根据对侧通风机编码进行分组
def group_by_ventilation_system(filtered):
    """
    按对侧通风机编码与其他记录的设备编码进行交叉匹配分组。
    
    逻辑步骤：
    1. 遍历所有扁平化记录，提取每条记录的设备编码，建立设备编码集合。
    2. 遍历所有记录，检查其对侧通风机编码是否存在于其他记录的设备编码中。
    3. 若匹配成功（对侧通风机编码非空且存在于设备编码集合），则按对侧通风机编码分组。
    4. 返回分组结果（仅包含有效匹配的记录）。

    示例：
    - 记录A：设备编码="2CC-99101"，对侧通风机编码="94007520xxxx"
    - 记录B：设备编码="94007520xxxx"，对侧通风机编码=（无关）
    -> 记录A 的对侧通风机编码与记录B 的设备编码匹配，A 被分组到"94007520xxxx"
    """
    from collections import defaultdict

    # 第一步：收集所有设备编码
    device_codes = set()
    for rec in filtered:
        device_code = rec.get("设备编码", "")
        if device_code:
            device_codes.add(device_code)

    # 第二步：按对侧通风机编码分组，仅保留其对侧通风机编码在设备编码集合中的记录
    grouped = defaultdict(list)
    for rec in filtered:
        opposite_fan_code = rec.get("对侧通风机编码", "")
        # 只有当对侧通风机编码非空且存在于其他记录的设备编码中时，才进行分组
        if opposite_fan_code and opposite_fan_code in device_codes:
            grouped[opposite_fan_code].append(rec)

    return dict(grouped)

# 监管状态常量
RISK_STATUS_WARNING = "02"
RISK_STATUS_NORMAL = "01"

# 处理状态判断：是否为停运状态
def is_shutdown_status(record):
    """
    判断记录是否处于停运状态
    
    停运条件：
    1. 处理状态 = "未处理"
    2. 处理状态 = "仅确认" 且 结束时间为空
    
    Args:
        record: 扁平化后的记录字典
    
    Returns:
        bool: True表示停运，False表示正常
    """
    deal_status = record.get("处理状态", "")
    end_time = record.get("结束时间", "")
    
    # 未处理状态直接判定为停运
    if deal_status == "未处理":
        return True
    
    # 仅确认且无结束时间也判定为停运
    if deal_status == "仅确认" and not end_time:
        return True
    
    return False


def define_outputs(org_val, system_name, sub_system_name, component_name, device_name, fault_level, risk_sta, worst_bus_no, all_bus_nos):
    """定义统一的输出格式"""
    return {
        "公司名称": org_val,
        "系统名称": system_name,
        "子系统名称": sub_system_name,
        "部件名称": component_name,
        "设备名称": device_name,
        "故障等级": fault_level,
        "监管状态": risk_sta,
        "严重故障主键": worst_bus_no,
        "所有故障主键": all_bus_nos
    }

# 构建风险通知
def build_risk_notification(shudown_device_list):
    """
    根据双机停运风险记录列表构建风险通知。
    
    Args:
        shudown_device_list: 双机停运风险记录列表，每项为 define_outputs 的返回值
    
    Returns:
        list: 风险通知列表
    """
    risk_list = []
    
    for risk_record in shudown_device_list:
        org_val = risk_record.get("公司名称", "")
        system_name = risk_record.get("系统名称", "")
        sub_system_name = risk_record.get("子系统名称", "")
        device_name = risk_record.get("设备名称", "")
        worst_bus_no = risk_record.get("严重故障主键", [])
        
        # 构建风险通知消息
        message = f"{org_val} {system_name} {sub_system_name} 的两台通风机（{device_name}）同时停运！"
        
        # 构建风险通知对象
        risk_notification = {
            "risk_sta": "01",
            "risk_notice": message,
            "risk_org": org_val,
            "bus_list": worst_bus_no if isinstance(worst_bus_no, list) else [worst_bus_no],
            "risk_creator": "SYS",
        }
        
        risk_list.append(risk_notification)
    
    return risk_list


# 两台通风机同时停运
def check_dual_shutdown(grouped_records, filtered_records):
    """
    检查是否存在双机停运情况
    
    Args:
        grouped_records: 按对侧通风机编码分组的记录 {对侧编码: [记录列表]}
        filtered_records: 所有过滤后的扁平化记录列表
    
    Returns:
        list: 双机停运的风险记录列表
    """
    shudown_device_list = []
    
    # 建立设备编码到记录的映射，便于快速查找
    device_to_record = {}
    for rec in filtered_records:
        device_code = rec.get("设备编码", "")
        if device_code:
            device_to_record[device_code] = rec
    
    # 遍历每个分组，检查是否双机停运
    for opposite_fan_code, related_records in grouped_records.items():
        # 检查对侧通风机本身的状态
        opposite_fan_record = device_to_record.get(opposite_fan_code)
        
        if not opposite_fan_record:
            continue
        
        # 判断对侧通风机是否停运
        opposite_fan_shutdown = is_shutdown_status(opposite_fan_record)
        
        # 检查与之关联的本侧通风机
        for current_record in related_records:
            current_shutdown = is_shutdown_status(current_record)
            
            # 如果双方都停运，则记录风险
            if current_shutdown and opposite_fan_shutdown:
                # 合并两台设备的记录用于分析
                combined_records = [current_record, opposite_fan_record]
                
                # 提取公共信息
                common_info = extract_common_info(combined_records, COMMON_INFO_KEYS)
                
                # 计算最高故障等级
                fault_level, worst_bus_no, all_bus_nos = determine_fault_level(
                    combined_records, LEVEL_PRIORITY
                )
                
                # 构建输出结果
                risk_record = define_outputs(
                    org_val=common_info.get("公司名称", ""),
                    system_name=common_info.get("系统名称", ""),
                    sub_system_name=common_info.get("子系统名称", ""),
                    component_name=common_info.get("部件名称", ""),
                    device_name=f"{current_record.get('设备名称', '')} & {opposite_fan_record.get('设备名称', '')}",
                    fault_level=fault_level,
                    risk_sta=RISK_STATUS_WARNING,
                    worst_bus_no=worst_bus_no,
                    all_bus_nos=all_bus_nos
                )
    
    return risk_record

def main(BUS_DATA, DATA_SET_ID, **filter_params):
    """
    通风机双机停运监控主流程
    
    Args:
        BUS_DATA: 包含通风机数据的字典或JSON字符串
        DATA_SET_ID: 数据集ID
        **filter_params: 其他过滤参数(model_name, deal_sta等)
    
    Returns:
        list: 双机停运风险记录列表
    """
    if isinstance(BUS_DATA, str):
        try:
            BUS_DATA = json.loads(BUS_DATA)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in BUS_DATA: {e}")
    
    # 步骤1: 构建扁平化记录
    flattened_records = build_flattened_records(BUS_DATA)
    
    # 步骤2: 数据过滤
    filtered_records = filter_records(
        flattened_records, 
        **filter_params
    )
    
    # 步骤3: 按对侧通风机编码分组
    grouped_records = group_by_ventilation_system(filtered_records)
    
    # 步骤4: 检查双机停运情况
    return check_dual_shutdown(grouped_records, filtered_records)