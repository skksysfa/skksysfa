from IPython.display import HTML, display


def show_output(title, text, background="#f5f5f5", text_color="#222222"):
    safe_text = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = f"""
    <div style='background:{background}; color:{text_color}; border:1px solid #ddd; border-radius:8px; padding:14px; margin:10px 0;'>
      <h4 style='margin:0 0 8px 0;'>{title}</h4>
      <pre style='white-space:pre-wrap; margin:0; font-family:Consolas, monospace;'>{safe_text}</pre>
    </div>
    """
    display(HTML(html))
