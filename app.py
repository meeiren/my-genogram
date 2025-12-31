import streamlit as st
import graphviz

# ==========================================
# 1. 繪圖核心 (邏輯不變，負責把資料變圖片)
# ==========================================
class GenogramRenderer:
    def __init__(self):
        self.dot = graphviz.Digraph(comment="Genogram")
        self.dot.attr(rankdir='TB', splines='ortho', ranksep='0.8', nodesep='0.5')
        self.dot.attr('node', fontname='Arial', fontsize='10')
        self.couples = set()

    def render(self, people_list, relationships):
        # --- 1. 畫人 (Nodes) ---
        for p in people_list:
            # 形狀
            if p['gender'] == 'Male': shape = 'box'
            elif p['gender'] == 'Female': shape = 'circle'
            elif p['gender'] == 'Pregnancy': shape = 'triangle'
            else: shape = 'diamond' # Unknown

            # 標籤 (名字 + 備註)
            label_parts = []
            name_display = p['name']
            if p.get('is_proband'):
                name_display = f"↙ P: {name_display}" # 先證者
            if p['status'] == 'Deceased':
                name_display = f"† {name_display}" # 死亡
            
            label_parts.append(name_display)
            
            # 醫學備註 (換行顯示)
            if p.get('notes'):
                label_parts.append(p['notes'].replace('\n', '\\n'))
            
            label = f"<{ '<BR/>'.join(label_parts) }>"

            # 樣式
            styles = []
            if p['status'] == 'Deceased': styles.append('diagonals')
            if p.get('medical') == 'Affected': 
                styles.append('filled'); fillcolor='black'; fontcolor='white'
            elif p.get('medical') == 'Carrier': 
                styles.append('filled'); fillcolor='lightgrey'; fontcolor='black'
            else:
                fillcolor='white'; fontcolor='black'

            self.dot.node(p['id'], label=label, shape=shape, 
                          style=",".join(styles), fillcolor=fillcolor, fontcolor=fontcolor,
                          width='0.7', height='0.7', fixedsize='false')

        # --- 2. 畫關係 (Edges) ---
        # 建立 ID 索引
        p_map = {p['id']: p for p in people_list}

        # A. 處理父母子女關係
        for p in people_list:
            father = p.get('father')
            mother = p.get('mother')
            if father and mother and father != "None" and mother != "None":
                # 預設關係樣式
                rel_type = "Married"
                # 檢查是否有特殊的婚姻關係設定 (離婚等)
                for r in relationships:
                    if (r['p1'] == father and r['p2'] == mother) or (r['p1'] == mother and r['p2'] == father):
                        rel_type = r['type']
                        break
                
                self._create_bond(father, mother, p['id'], rel_type)

        # B. 處理沒有子女的配偶 (畫虛線或連線，這裡簡化處理)
        # (進階功能，暫略以保持程式穩定，目前主要靠「有子女」來觸發連線)

        return self.dot

    def _create_bond(self, p1, p2, child_id, rel_type):
        ids = sorted([p1, p2])
        bond_id = f"bond_{ids[0]}_{ids[1]}"
        
        edge_label = ""
        style = "solid"
        if rel_type == "Divorced": edge_label = "//"
        elif rel_type == "Cohabitation": style = "dashed"
        
        if bond_id not in self.couples:
            self.dot.node(bond_id, shape='point', width='0.01', height='0.01')
            with self.dot.subgraph() as s:
                s.attr(rank='same'); s.node(p1); s.node(p2)
            
            self.dot.edge(p1, bond_id, dir='none', label=edge_label, style=style)
            self.dot.edge(p2, bond_id, dir='none', style=style)
            self.couples.add(bond_id)
        
        self.dot.edge(bond_id, child_id)

# ==========================================
# 2. Streamlit 互動介面
# ==========================================
st.set_page_config(page_title="家族譜編輯器", page_icon="🧬", layout="wide")
st.title("🧬 互動式家族譜編輯器")

# --- 初始化資料庫 ---
if 'people' not in st.session_state: st.session_state['people'] = []
if 'relationships' not in st.session_state: st.session_state['relationships'] = []

# --- 分頁設計 ---
tab1, tab2, tab3 = st.tabs(["1️⃣ 新增成員", "2️⃣ 設定關係", "3️⃣ 檢視與管理"])

# --- Tab 1: 輸入資料 ---
with tab1:
    col1, col2 = st.columns(2)
    # 基本資料
    name = col1.text_input("姓名/代號", placeholder="例如: II-1 或 爺爺")
    gender = col2.selectbox("性別/形狀", ["Male", "Female", "Unknown", "Pregnancy"], 
                            format_func=lambda x: {"Male":"男 (方)", "Female":"女 (圓)", "Unknown":"未知 (菱形)", "Pregnancy":"懷孕 (三角)"}[x])
    
    col3, col4 = st.columns(2)
    status = col3.selectbox("生存狀態", ["Alive", "Deceased"], format_func=lambda x: "存活" if x=="Alive" else "死亡 (斜線)")
    medical = col4.selectbox("患病標示", ["Healthy", "Affected", "Carrier"], format_func=lambda x: {"Healthy":"健康 (白)", "Affected":"患病 (黑)", "Carrier":"帶因 (灰)"}[x])

    # 進階標示
    notes = st.text_area("醫學備註 (診斷/死因)", placeholder="例如: 60y died\nAMI心肌梗塞\n(可換行)")
    is_proband = st.checkbox("是先證者 (Proband)? (加上 P 箭頭)")

    st.markdown("---")
    st.write("👨‍👩‍👦 **設定父母 (若為第一代祖先請留空)**")
    
    # 這裡的邏輯：從已輸入的人當中選父母
    existing_ids = ["None"] + [p['id'] for p in st.session_state.people]
    c_fa, c_mo = st.columns(2)
    father = c_fa.selectbox("父親", existing_ids)
    mother = c_mo.selectbox("母親", existing_ids)

    if st.button("➕ 加入此成員", type="primary", use_container_width=True):
        if name:
            new_id = f"{len(st.session_state.people)}_{name}" # 自動產生唯一ID
            new_person = {
                'id': new_id, 'name': name, 'gender': gender,
                'status': status, 'medical': medical,
                'notes': notes, 'is_proband': is_proband,
                'father': father, 'mother': mother
            }
            st.session_state.people.append(new_person)
            st.toast(f"成功加入: {name}", icon="✅")
        else:
            st.error("請輸入姓名")

# --- Tab 2: 關係管理 (離婚等) ---
with tab2:
    st.info("💡 預設父母皆為「已婚 (實線)」。若有離婚或同居，請在此設定。")
    if len(st.session_state.people) >= 2:
        c1, c2, c3 = st.columns(3)
        ids = [p['id'] for p in st.session_state.people]
        p1 = c1.selectbox("成員 A", ids, key="r_p1")
        p2 = c2.selectbox("成員 B", ids, key="r_p2")
        r_type = c3.selectbox("關係類型", ["Married", "Divorced", "Cohabitation"], 
                              format_func=lambda x: {"Married":"已婚","Divorced":"離婚 (//)","Cohabitation":"同居 (虛線)"}[x])
        
        if st.button("🔗 設定特殊關係"):
            if p1 != p2:
                # 移除舊的相同關係 (若有)
                st.session_state.relationships = [r for r in st.session_state.relationships if not ({r['p1'], r['p2']} == {p1, p2})]
                # 加入新關係
                st.session_state.relationships.append({'p1': p1, 'p2': p2, 'type': r_type})
                st.success(f"已設定 {p1} 與 {p2} 為 {r_type}")
            else:
                st.error("不能選同一人")
        
        # 顯示目前設定的特殊關係
        if st.session_state.relationships:
            st.write("📜 目前特殊關係列表:")
            for r in st.session_state.relationships:
                st.caption(f"{r['p1']} <--> {r['p2']} : {r['type']}")

# --- Tab 3: 檢視與繪圖 ---
with tab3:
    if st.session_state.people:
        st.subheader("📊 家族譜預覽")
        renderer = GenogramRenderer()
        try:
            graph = renderer.render(st.session_state.people, st.session_state.relationships)
            st.graphviz_chart(graph, use_container_width=True)
        except Exception as e:
            st.error(f"繪圖錯誤: {e}")

        st.divider()
        st.subheader("📋 成員清單")
        # 簡易刪除功能
        for i, p in enumerate(st.session_state.people):
            col_txt, col_del = st.columns([4, 1])
            with col_txt:
                st.text(f"{p['name']} ({p['gender']}) - 父:{p['father'].split('_')[-1] if 'None' not in p['father'] else '無'}")
            with col_del:
                if st.button("刪除", key=f"del_{i}"):
                    st.session_state.people.pop(i)
                    st.rerun()
        
        if st.button("🗑️ 全部清空重來", type="primary"):
            st.session_state.people = []
            st.session_state.relationships = []
            st.rerun()
    else:
        st.info("👈 目前是空的，請到「1️⃣ 新增成員」開始輸入資料。")
