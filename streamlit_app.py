"""Streamlit frontend for Data Curator."""

import streamlit as st
import requests
import pandas as pd
import json
import os
from typing import Optional, Dict, Any
from PIL import Image
import plotly.express as px
import plotly.graph_objects as go

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

class APIClient:
    """Client for interacting with the FastAPI backend."""
    
    def __init__(self, base_url: str, token: Optional[str] = None):
        self.base_url = base_url
        self.token = token
        self.headers = {}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
    
    def login(self, email: str, password: str) -> Dict[str, Any]:
        """Login and get access token."""
        response = requests.post(
            f"{self.base_url}/auth/login",
            data={"email": email, "password": password}
        )
        if response.status_code == 200:
            data = response.json()
            self.token = data["access_token"]
            self.headers["Authorization"] = f"Bearer {self.token}"
            return data
        else:
            raise Exception(f"Login failed: {response.text}")
    
    def get_datasets(self):
        """Get all datasets."""
        response = requests.get(f"{self.base_url}/datasets", headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def create_dataset(self, name: str, modality: str = "image"):
        """Create a new dataset."""
        response = requests.post(
            f"{self.base_url}/datasets",
            json={"name": name, "modality": modality},
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def upload_files(self, dataset_id: int, files):
        """Upload files to a dataset."""
        files_data = []
        for file in files:
            files_data.append(("files", (file.name, file, file.type)))
        
        response = requests.post(
            f"{self.base_url}/datasets/{dataset_id}/upload",
            files=files_data,
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def get_items(self, dataset_id: int, skip: int = 0, limit: int = 100):
        """Get items from a dataset."""
        response = requests.get(
            f"{self.base_url}/datasets/{dataset_id}/items",
            params={"skip": skip, "limit": limit},
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def label_item(self, dataset_id: int, item_id: int, label: str):
        """Add label to an item."""
        response = requests.post(
            f"{self.base_url}/datasets/{dataset_id}/items/{item_id}/label",
            json={"label": label, "annotator_id": 1},  # TODO: Get from session
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def get_metrics(self, dataset_id: int):
        """Get dataset metrics."""
        response = requests.get(
            f"{self.base_url}/datasets/{dataset_id}/metrics",
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()
    
    def export_dataset(self, dataset_id: int, format_type: str):
        """Export dataset."""
        response = requests.get(
            f"{self.base_url}/datasets/{dataset_id}/export",
            params={"format": format_type},
            headers=self.headers
        )
        response.raise_for_status()
        return response.json() if format_type == "coco" else response.text
    
    def trigger_auto_label(self, dataset_id: int):
        """Trigger auto-labeling."""
        response = requests.post(
            f"{self.base_url}/datasets/{dataset_id}/auto_label",
            headers=self.headers
        )
        response.raise_for_status()
        return response.json()

def init_session_state():
    """Initialize session state variables."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "api_client" not in st.session_state:
        st.session_state.api_client = APIClient(API_BASE_URL)
    if "current_dataset" not in st.session_state:
        st.session_state.current_dataset = None

def login_page():
    """Login page."""
    st.title("🤖 Data Curator - Login")
    
    with st.form("login_form"):
        email = st.text_input("Email", value="admin@example.com")
        password = st.text_input("Password", type="password", value="admin123")
        submit = st.form_submit_button("Login")
        
        if submit:
            try:
                st.session_state.api_client.login(email, password)
                st.session_state.authenticated = True
                st.success("Login successful!")
                st.rerun()
            except Exception as e:
                st.error(f"Login failed: {e}")

def dataset_selection_sidebar():
    """Dataset selection in sidebar."""
    st.sidebar.title("📁 Datasets")
    
    try:
        datasets = st.session_state.api_client.get_datasets()
        
        if datasets:
            dataset_options = {f"{ds['name']} ({ds['item_count']} items)": ds for ds in datasets}
            selected = st.sidebar.selectbox("Select Dataset", list(dataset_options.keys()))
            
            if selected:
                st.session_state.current_dataset = dataset_options[selected]
        else:
            st.sidebar.info("No datasets found. Create one first!")
            
    except Exception as e:
        st.sidebar.error(f"Error loading datasets: {e}")

def upload_page():
    """Dataset upload page."""
    st.title("📤 Upload Dataset")
    
    # Create new dataset
    st.subheader("Create New Dataset")
    with st.form("create_dataset"):
        dataset_name = st.text_input("Dataset Name")
        modality = st.selectbox("Modality", ["image", "text"])
        create_submit = st.form_submit_button("Create Dataset")
        
        if create_submit and dataset_name:
            try:
                dataset = st.session_state.api_client.create_dataset(dataset_name, modality)
                st.success(f"Created dataset: {dataset['name']}")
                st.session_state.current_dataset = dataset
                st.rerun()
            except Exception as e:
                st.error(f"Error creating dataset: {e}")
    
    # Upload files to existing dataset
    if st.session_state.current_dataset:
        st.subheader(f"Upload to: {st.session_state.current_dataset['name']}")
        
        uploaded_files = st.file_uploader(
            "Choose images",
            type=["jpg", "jpeg", "png", "bmp", "tiff"],
            accept_multiple_files=True
        )
        
        if uploaded_files and st.button("Upload Files"):
            try:
                with st.spinner("Uploading files..."):
                    result = st.session_state.api_client.upload_files(
                        st.session_state.current_dataset["id"],
                        uploaded_files
                    )
                st.success(f"Uploaded {len(result['files'])} files")
                
                # Trigger auto-labeling
                if st.button("Start Auto-Labeling"):
                    task = st.session_state.api_client.trigger_auto_label(
                        st.session_state.current_dataset["id"]
                    )
                    st.info(f"Auto-labeling started. Task ID: {task['task_id']}")
                    
            except Exception as e:
                st.error(f"Upload failed: {e}")

def review_page():
    """Review and annotation page."""
    if not st.session_state.current_dataset:
        st.warning("Please select a dataset first.")
        return
    
    st.title(f"🔍 Review: {st.session_state.current_dataset['name']}")
    
    try:
        items = st.session_state.api_client.get_items(
            st.session_state.current_dataset["id"],
            limit=50
        )
        
        if not items:
            st.info("No items found in this dataset.")
            return
        
        # Filter controls
        col1, col2 = st.columns(2)
        with col1:
            show_unlabeled = st.checkbox("Show only unlabeled", value=True)
        with col2:
            confidence_threshold = st.slider("Min confidence", 0.0, 1.0, 0.5)
        
        # Filter items
        filtered_items = []
        for item in items:
            if show_unlabeled and item["labeled"]:
                continue
            if item["proposed_confidence"] and item["proposed_confidence"] < confidence_threshold:
                continue
            filtered_items.append(item)
        
        if not filtered_items:
            st.info("No items match the current filters.")
            return
        
        # Pagination
        items_per_page = 5
        total_pages = (len(filtered_items) - 1) // items_per_page + 1
        page = st.selectbox("Page", range(1, total_pages + 1)) - 1
        
        start_idx = page * items_per_page
        end_idx = min(start_idx + items_per_page, len(filtered_items))
        page_items = filtered_items[start_idx:end_idx]
        
        # Display items for annotation
        for item in page_items:
            with st.container():
                col1, col2 = st.columns([1, 2])
                
                with col1:
                    # Try to display image
                    try:
                        # For demo, show placeholder since we can't access local files
                        st.image("https://via.placeholder.com/224x224", width=224)
                    except:
                        st.write("📷 Image preview not available")
                
                with col2:
                    st.write(f"**File:** {item['filename']}")
                    st.write(f"**Proposed Label:** {item['proposed_label'] or 'None'}")
                    st.write(f"**Confidence:** {item['proposed_confidence']:.3f}" if item['proposed_confidence'] else "No confidence")
                    st.write(f"**Status:** {'✅ Labeled' if item['labeled'] else '⏳ Unlabeled'}")
                    
                    if item["human_label"]:
                        st.write(f"**Human Label:** {item['human_label']}")
                    
                    # Annotation interface
                    if not item["labeled"]:
                        with st.form(f"label_form_{item['id']}"):
                            col_a, col_b = st.columns([2, 1])
                            with col_a:
                                new_label = st.text_input(
                                    "Label",
                                    value=item["proposed_label"] or "",
                                    key=f"label_{item['id']}"
                                )
                            with col_b:
                                submit_label = st.form_submit_button("Save Label")
                            
                            if submit_label and new_label:
                                try:
                                    st.session_state.api_client.label_item(
                                        st.session_state.current_dataset["id"],
                                        item["id"],
                                        new_label
                                    )
                                    st.success("Label saved!")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error saving label: {e}")
                
                st.divider()
                
    except Exception as e:
        st.error(f"Error loading items: {e}")

def dashboard_page():
    """Dataset dashboard with metrics and visualizations."""
    if not st.session_state.current_dataset:
        st.warning("Please select a dataset first.")
        return
    
    st.title(f"📊 Dashboard: {st.session_state.current_dataset['name']}")
    
    try:
        metrics = st.session_state.api_client.get_metrics(
            st.session_state.current_dataset["id"]
        )
        
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Items", metrics["total_items"])
        with col2:
            st.metric("Labeled Items", metrics["labeled_items"])
        with col3:
            completion_rate = (metrics["labeled_items"] / metrics["total_items"] * 100) if metrics["total_items"] > 0 else 0
            st.metric("Completion", f"{completion_rate:.1f}%")
        with col4:
            avg_conf = metrics["avg_confidence"]
            st.metric("Avg Confidence", f"{avg_conf:.3f}" if avg_conf else "N/A")
        
        # Label distribution
        if metrics["label_distribution"]:
            st.subheader("Label Distribution")
            labels = list(metrics["label_distribution"].keys())
            counts = list(metrics["label_distribution"].values())
            
            fig = px.bar(x=labels, y=counts, title="Label Distribution")
            st.plotly_chart(fig, use_container_width=True)
        
        # Export section
        st.subheader("Export Dataset")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("Export as COCO JSON"):
                try:
                    data = st.session_state.api_client.export_dataset(
                        st.session_state.current_dataset["id"], "coco"
                    )
                    st.download_button(
                        "Download COCO JSON",
                        json.dumps(data, indent=2),
                        f"dataset_{st.session_state.current_dataset['id']}_coco.json",
                        "application/json"
                    )
                except Exception as e:
                    st.error(f"Export failed: {e}")
        
        with col2:
            if st.button("Export as CSV"):
                try:
                    data = st.session_state.api_client.export_dataset(
                        st.session_state.current_dataset["id"], "csv"
                    )
                    st.download_button(
                        "Download CSV",
                        data,
                        f"dataset_{st.session_state.current_dataset['id']}.csv",
                        "text/csv"
                    )
                except Exception as e:
                    st.error(f"Export failed: {e}")
        
    except Exception as e:
        st.error(f"Error loading metrics: {e}")

def main():
    """Main application."""
    st.set_page_config(
        page_title="Data Curator",
        page_icon="🤖",
        layout="wide"
    )
    
    init_session_state()
    
    if not st.session_state.authenticated:
        login_page()
        return
    
    # Sidebar navigation
    dataset_selection_sidebar()
    
    st.sidebar.divider()
    page = st.sidebar.radio(
        "Navigation",
        ["📤 Upload", "🔍 Review", "📊 Dashboard"]
    )
    
    # Logout button
    if st.sidebar.button("Logout"):
        st.session_state.authenticated = False
        st.session_state.api_client = APIClient(API_BASE_URL)
        st.rerun()
    
    # Main content
    if page == "📤 Upload":
        upload_page()
    elif page == "🔍 Review":
        review_page()
    elif page == "📊 Dashboard":
        dashboard_page()

if __name__ == "__main__":
    main()