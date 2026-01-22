def define_outputs(org_val, risk_sta, to_patrol_bus_nos, not_patrol_bus_nos, all_bus_nos, user_name, user_role, to_patrol_type="", not_patrol_type=""):
    """定义巡查数据的输出格式"""
    return {
        "公司信息": org_val,
        "监管状态": risk_sta,
        "待巡查数据": to_patrol_bus_nos,
        "未巡查数据": not_patrol_bus_nos,
        "所有巡查数据": all_bus_nos,
        "人员名称": user_name,
        "人员角色": user_role,
        "待巡查地点类型": to_patrol_type,
        "未巡查地点类型": not_patrol_type
    }

def main(BUS_DATA, DATA_SET_ID="PatrolCheck"):
    """
    巡查数据监管分析主函数
    
    参数:
        BUS_DATA: 业务数据（JSON字符串或列表）
        DATA_SET_ID: 数据集ID，默认为"PatrolCheck"
    
    数据字段说明:
        - 公司（所属公司）
        - 时间主键
        - 编号
        - 角色
        - 人员身份证号
        - 人员姓名
        - 巡查周期
        - 待巡查地点类型
        - 未巡查地点类型
    
    返回:
        包含监管状态和相关信息的字典，包括:
        1. 人员待巡查数据主键
        2. 人员未巡查数据主键
        3. 人员所有待巡查+未巡查数据主键
        4. 人员名称
        5. 人员角色
        6. 公司信息
        7. 监管状态
    """
    import json
    from collections import defaultdict
    
    # 解析输入数据
    if isinstance(BUS_DATA, str):
        try:
            BUS_DATA = json.loads(BUS_DATA)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in BUS_DATA: {e}")
    
    # 过滤指定数据集的记录
    filtered_records = [item for item in BUS_DATA if item.get("dataSetId") == DATA_SET_ID]
    
    if not filtered_records:
        return define_outputs("", "02", [], [], [], "", "", "", "")
    
    # 按 busNo 分组
    grouped = defaultdict(list)
    for rec in filtered_records:
        grouped[rec["busNo"]].append(rec)
    
    # 构建每条记录的扁平视图
    record_list = []
    for bus_no, records in grouped.items():
        flat = {}
        org_val = ""
        
        for r in records:
            key = r.get("columnKey")
            val = r.get("columnVal", "")
            flat[key] = val
            
            if r.get("orgVal"):
                org_val = r["orgVal"]
        
        flat["busNo"] = bus_no
        flat["orgVal"] = org_val
        record_list.append(flat)
    
    if not record_list:
        return define_outputs("", "02", [], [], [], "", "", "", "")
    
    # 提取公共信息和第一条记录的地点类型
    org_val = ""
    user_name = ""
    user_role = ""
    first_record_to_patrol_type = ""
    first_record_not_patrol_type = ""
    
    for idx, rec in enumerate(record_list):
        if not org_val and rec.get("orgVal"):
            org_val = rec["orgVal"]
        if not user_name and rec.get("人员姓名"):
            user_name = rec["人员姓名"]
        if not user_role and rec.get("角色"):
            user_role = rec["角色"]
        # 提取第一条记录的地点类型
        if idx == 0:
            first_record_to_patrol_type = rec.get("待巡查地点类型", "")
            first_record_not_patrol_type = rec.get("未巡查地点类型", "")
        if org_val and user_name and user_role:
            break
    
    # 分类收集主键：待巡查 vs 未巡查
    to_patrol_bus_nos = []  # 待巡查数据主键
    not_patrol_bus_nos = []  # 未巡查数据主键
    
    for rec in record_list:
        bus_no = rec["busNo"]
        # 判断是待巡查还是未巡查
        # 如果有"待巡查地点类型"且有值，则为待巡查
        # 如果有"未巡查地点类型"且有值，则为未巡查
        to_patrol_type = rec.get("待巡查地点类型", "").strip()
        not_patrol_type = rec.get("未巡查地点类型", "").strip()
        
        if not_patrol_type:
            # 有未巡查地点类型，归类为未巡查
            if bus_no not in not_patrol_bus_nos:
                not_patrol_bus_nos.append(bus_no)
        elif to_patrol_type:
            # 只有待巡查地点类型，归类为待巡查
            if bus_no not in to_patrol_bus_nos:
                to_patrol_bus_nos.append(bus_no)
        else:
            # 如果两者都没有明确值，默认归类为待巡查
            if bus_no not in to_patrol_bus_nos and bus_no not in not_patrol_bus_nos:
                to_patrol_bus_nos.append(bus_no)
    
    # 所有主键（待巡查 + 未巡查）
    all_bus_nos = to_patrol_bus_nos + not_patrol_bus_nos
    
    # 传递过来的数据默认都是有问题的数据
    # 因此监管状态默认为 "01" (风险状态)
    risk_sta = "01"
    
    return define_outputs(
        org_val=org_val,
        risk_sta=risk_sta,
        to_patrol_bus_nos=to_patrol_bus_nos,
        not_patrol_bus_nos=not_patrol_bus_nos,
        all_bus_nos=all_bus_nos,
        user_name=user_name,
        user_role=user_role,
        to_patrol_type=first_record_to_patrol_type,
        not_patrol_type=first_record_not_patrol_type
    )


# 测试示例
if __name__ == "__main__":
    print("="*60)
    print("=" * 20 + " 巡查数据分析测试 " + "=" * 20)
    print("="*60)
    
    # 测试数据1：混合待巡查和未巡查数据
    print("\n【测试1】混合待巡查和未巡查数据")
    print("-" * 60)
    
    patrol_test_data_1 = [
        # 第一条记录：张三 - 未巡查主通风机房
        {
            "busId": "2001234567890123456",
            "pgmId": "B7OMS00320",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123456",
            "orgVal": "榆横煤电",
            "busDtm": "2025-01-20 08:00:00.0",
            "columnKey": "人员姓名",
            "columnVal": "张三"
        },
        {
            "busId": "2001234567890123456",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123456",
            "orgVal": "榆横煤电",
            "columnKey": "角色",
            "columnVal": "安全员"
        },
        {
            "busId": "2001234567890123456",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123456",
            "orgVal": "榆横煤电",
            "columnKey": "人员身份证号",
            "columnVal": "610112199001011234"
        },
        {
            "busId": "2001234567890123456",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123456",
            "orgVal": "榆横煤电",
            "columnKey": "巡查周期",
            "columnVal": "每日"
        },
        {
            "busId": "2001234567890123456",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123456",
            "orgVal": "榆横煤电",
            "columnKey": "未巡查地点类型",
            "columnVal": "主通风机房"
        },
        # 第二条记录：李四 - 待巡查变电所
        {
            "busId": "2001234567890123457",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123457",
            "orgVal": "榆横煤电",
            "columnKey": "人员姓名",
            "columnVal": "李四"
        },
        {
            "busId": "2001234567890123457",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123457",
            "orgVal": "榆横煤电",
            "columnKey": "角色",
            "columnVal": "巡检员"
        },
        {
            "busId": "2001234567890123457",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123457",
            "orgVal": "榆横煤电",
            "columnKey": "待巡查地点类型",
            "columnVal": "变电所"
        },
        # 第三条记录：王五 - 未巡查配电室
        {
            "busId": "2001234567890123458",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123458",
            "orgVal": "榆横煤电",
            "columnKey": "人员姓名",
            "columnVal": "王五"
        },
        {
            "busId": "2001234567890123458",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123458",
            "orgVal": "榆横煤电",
            "columnKey": "角色",
            "columnVal": "电工"
        },
        {
            "busId": "2001234567890123458",
            "dataSetId": "PatrolCheck",
            "busNo": "2001234567890123458",
            "orgVal": "榆横煤电",
            "columnKey": "未巡查地点类型",
            "columnVal": "配电室"
        }
    ]
    
    result1 = main(patrol_test_data_1)
    print("\n分析结果:")
    for key, value in result1.items():
        print(f"  {key}: {value}")
    
    # 测试数据2：全部为待巡查数据
    print("\n" + "="*60)
    print("【测试2】全部为待巡查数据")
    print("-" * 60)
    
    patrol_test_data_2 = [
        {
            "busId": "2002000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000001",
            "orgVal": "神木煤矿",
            "columnKey": "人员姓名",
            "columnVal": "赵六"
        },
        {
            "busId": "2002000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000001",
            "orgVal": "神木煤矿",
            "columnKey": "角色",
            "columnVal": "班长"
        },
        {
            "busId": "2002000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000001",
            "orgVal": "神木煤矿",
            "columnKey": "待巡查地点类型",
            "columnVal": "井下作业面"
        },
        {
            "busId": "2002000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000002",
            "orgVal": "神木煤矿",
            "columnKey": "人员姓名",
            "columnVal": "钱七"
        },
        {
            "busId": "2002000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000002",
            "orgVal": "神木煤矿",
            "columnKey": "角色",
            "columnVal": "安全监督员"
        },
        {
            "busId": "2002000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2002000000000000002",
            "orgVal": "神木煤矿",
            "columnKey": "待巡查地点类型",
            "columnVal": "提升机房"
        }
    ]
    
    result2 = main(patrol_test_data_2)
    print("\n分析结果:")
    for key, value in result2.items():
        print(f"  {key}: {value}")
    
    # 测试数据3：全部为未巡查数据
    print("\n" + "="*60)
    print("【测试3】全部为未巡查数据")
    print("-" * 60)
    
    patrol_test_data_3 = [
        {
            "busId": "2003000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000001",
            "orgVal": "府谷煤业",
            "columnKey": "人员姓名",
            "columnVal": "孙八"
        },
        {
            "busId": "2003000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000001",
            "orgVal": "府谷煤业",
            "columnKey": "角色",
            "columnVal": "检修工"
        },
        {
            "busId": "2003000000000000001",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000001",
            "orgVal": "府谷煤业",
            "columnKey": "未巡查地点类型",
            "columnVal": "水泵房"
        },
        {
            "busId": "2003000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000002",
            "orgVal": "府谷煤业",
            "columnKey": "人员姓名",
            "columnVal": "周九"
        },
        {
            "busId": "2003000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000002",
            "orgVal": "府谷煤业",
            "columnKey": "角色",
            "columnVal": "技术员"
        },
        {
            "busId": "2003000000000000002",
            "dataSetId": "PatrolCheck",
            "busNo": "2003000000000000002",
            "orgVal": "府谷煤业",
            "columnKey": "未巡查地点类型",
            "columnVal": "压风机房"
        }
    ]
    
    result3 = main(patrol_test_data_3)
    print("\n分析结果:")
    for key, value in result3.items():
        print(f"  {key}: {value}")
    
    # 测试数据4：空数据测试
    print("\n" + "="*60)
    print("【测试4】空数据测试")
    print("-" * 60)
    
    result4 = main([])
    print("\n分析结果:")
    for key, value in result4.items():
        print(f"  {key}: {value}")
    
    # 数据统计汇总
    print("\n" + "="*60)
    print("=" * 22 + " 测试汇总 " + "=" * 22)
    print("="*60)
    print("="*60)