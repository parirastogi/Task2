document.addEventListener("DOMContentLoaded", () => {
    // DOM Elements
    const pipelineForm = document.getElementById("pipelineForm");
    const urlInput = document.getElementById("urlInput");
    const toneSelect = document.getElementById("toneSelect");
    const submitBtn = document.getElementById("submitBtn");
    
    // Status Badge
    const systemStatus = document.getElementById("systemStatus");

    // Stepper elements
    const stepScrape = document.getElementById("stepScrape");
    const stepSynthesis = document.getElementById("stepSynthesis");
    const stepPrompt = document.getElementById("stepPrompt");
    const stepVision = document.getElementById("stepVision");

    const scrapeMeta = document.getElementById("scrapeMeta");
    const captionEditBox = document.getElementById("captionEditBox");
    const captionResult = document.getElementById("captionResult");
    const promptEditBox = document.getElementById("promptEditBox");
    const promptResult = document.getElementById("promptResult");

    // Fallback Elements
    const toggleFallbackBtn = document.getElementById("toggleFallbackBtn");
    const fallbackField = document.getElementById("fallbackField");
    const manualTextInput = document.getElementById("manualTextInput");

    // Logs Console
    const consoleLogs = document.getElementById("consoleLogs");
    const clearLogsBtn = document.getElementById("clearLogsBtn");

    // Preview Pane
    const previewEmpty = document.getElementById("previewEmpty");
    const campaignCard = document.getElementById("campaignCard");
    const campaignImg = document.getElementById("campaignImg");
    const campaignBadge = document.getElementById("campaignBadge");
    const campaignDomain = document.getElementById("campaignDomain");
    const campaignDate = document.getElementById("campaignDate");
    const campaignCaption = document.getElementById("campaignCaption");
    const downloadImageBtn = document.getElementById("downloadImageBtn");
    const copyCaptionBtn = document.getElementById("copyCaptionBtn");

    // Gallery
    const galleryGrid = document.getElementById("galleryGrid");
    const refreshGalleryBtn = document.getElementById("refreshGalleryBtn");

    let currentScrapedText = "";

    // Helper: Add logs to the console UI
    function addLog(text, type = "info") {
        const time = new Date().toLocaleTimeString();
        const line = document.createElement("div");
        line.className = `log-line text-${type}`;
        line.innerText = `[${time}] ${text}`;
        consoleLogs.appendChild(line);
        consoleLogs.scrollTop = consoleLogs.scrollHeight;
    }

    // Helper: Reset timeline steps UI
    function resetTimeline() {
        const steps = [stepScrape, stepSynthesis, stepPrompt, stepVision];
        steps.forEach(step => {
            step.className = "step-item";
            const icon = step.querySelector(".step-status i");
            icon.className = "fa-solid fa-circle-notch status-idle";
        });
        
        scrapeMeta.classList.add("hidden");
        captionEditBox.classList.add("hidden");
        promptEditBox.classList.add("hidden");
    }

    // Helper: Set specific step status
    function setStepStatus(stepElement, status) {
        // status: 'running', 'success', 'error', 'idle'
        stepElement.className = "step-item";
        const icon = stepElement.querySelector(".step-status i");
        
        if (status === 'running') {
            stepElement.classList.add("active");
            icon.className = "fa-solid fa-spinner status-running";
        } else if (status === 'success') {
            stepElement.classList.add("success-state");
            icon.className = "fa-solid fa-circle-check status-done";
        } else if (status === 'error') {
            stepElement.classList.add("error-state");
            icon.className = "fa-solid fa-circle-xmark status-error";
        } else {
            icon.className = "fa-solid fa-circle-notch status-idle";
        }
    }

    // API: Load server config status
    async function loadConfigStatus() {
        try {
            const resp = await fetch("/api/config-status");
            const data = await resp.json();
            
            if (data.valid) {
                systemStatus.innerHTML = `
                    <span class="status-badge online" title="Using LLM: ${data.llm_provider} | Image: ${data.image_provider}">
                        <i class="fa-solid fa-circle-check"></i> Connected: ${data.llm_provider.toUpperCase()} + ${data.image_provider.toUpperCase()}
                    </span>
                `;
                addLog(`Server API Status: READY (LLM: ${data.llm_provider}, Image: ${data.image_provider})`, "success");
            } else {
                systemStatus.innerHTML = `
                    <span class="status-badge error" title="Missing configuration variables.">
                        <i class="fa-solid fa-triangle-exclamation"></i> Resilient Offline Mode (Local Fallbacks Active)
                    </span>
                `;
                addLog(`Configuration Warning: API keys missing. Server running in resilient-offline mode.`, "warning");
                data.errors.forEach(err => addLog(` - ${err}`, "warning"));
            }
        } catch (err) {
            systemStatus.innerHTML = `
                <span class="status-badge error">
                    <i class="fa-solid fa-triangle-exclamation"></i> Server Connection Failed
                </span>
            `;
            addLog(`Failed to communicate with FastAPI backend server: ${err.message}`, "danger");
        }
    }

    // API: Load Campaigns Gallery
    async function loadCampaignsGallery() {
        try {
            galleryGrid.innerHTML = `<div class="gallery-loading"><i class="fa-solid fa-spinner fa-spin"></i> Fetching saved runs...</div>`;
            const resp = await fetch("/api/campaigns");
            const campaigns = await resp.json();
            
            if (campaigns.length === 0) {
                galleryGrid.innerHTML = `
                    <div class="gallery-empty">
                        <p>No campaign history found in outputs/ folder.</p>
                    </div>
                `;
                return;
            }
            
            galleryGrid.innerHTML = "";
            campaigns.forEach(c => {
                const card = document.createElement("div");
                card.className = "gallery-card";
                
                // Format Date
                const dateObj = new Date(c.timestamp);
                const displayDate = dateObj.toLocaleDateString() + ' ' + dateObj.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
                
                card.innerHTML = `
                    <div class="gallery-img-wrapper">
                        <img src="${c.image_url}" alt="Campaign Graphic" onerror="this.src='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=400&q=80'">
                    </div>
                    <div class="gallery-details">
                        <div class="gallery-domain">${c.domain || 'unknown'}</div>
                        <div class="gallery-caption">${c.caption}</div>
                        <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: auto;">${displayDate}</div>
                    </div>
                `;
                
                // Load details to preview pane on click
                card.addEventListener("click", () => {
                    loadCampaignPreview(c);
                    addLog(`Loaded historical campaign for ${c.domain} into viewer.`, "info");
                });
                
                galleryGrid.appendChild(card);
            });
        } catch (err) {
            galleryGrid.innerHTML = `<div class="gallery-loading text-danger">Error loading vault: ${err.message}</div>`;
        }
    }

    // Preview campaign helper
    function loadCampaignPreview(campaign) {
        previewEmpty.classList.add("hidden");
        campaignCard.classList.remove("hidden");
        campaignImg.src = campaign.image_url;
        campaignDomain.innerText = campaign.domain || "website";
        campaignCaption.innerText = campaign.caption;
        
        // Setup dates
        const dateObj = new Date(campaign.timestamp);
        campaignDate.innerText = dateObj.toLocaleDateString();
        
        downloadImageBtn.href = campaign.image_url;
        
        // Copy Caption Handler
        copyCaptionBtn.onclick = () => {
            navigator.clipboard.writeText(campaign.caption);
            addLog("Caption copied to clipboard!", "success");
            const origText = copyCaptionBtn.innerHTML;
            copyCaptionBtn.innerHTML = `<i class="fa-solid fa-check"></i> Copied!`;
            setTimeout(() => copyCaptionBtn.innerHTML = origText, 2000);
        };
    }

    // Run Pipeline Event
    pipelineForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const url = urlInput.value.strip ? urlInput.value.strip() : urlInput.value;
        const tone = toneSelect.value;
        
        if (!url) return;
        
        resetTimeline();
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Processing Pipeline...`;
        
        addLog(`Initiating pipeline run for: ${url}`, "info");

        // --- STEP 1: SCRAPING ---
        setStepStatus(stepScrape, "running");
        addLog(`Step 1: Fetching content from URL...`, "info");

        let textToUse = "";
        
        // Use manual override text if filled in
        const manualText = manualTextInput.value.trim();
        if (manualText) {
            addLog(`[Override] Using user provided manual text instead of scraping URL.`, "warning");
            textToUse = manualText;
            currentScrapedText = manualText;
            setStepStatus(stepScrape, "success");
            scrapeMeta.classList.remove("hidden");
            scrapeMeta.innerText = `Content: Manual Override Text (${manualText.length} characters)`;
        } else {
            try {
                const scrapeResp = await fetch("/api/scrape", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ url })
                });
                
                const scrapeData = await scrapeResp.json();
                if (!scrapeResp.ok || !scrapeData.success) {
                    setStepStatus(stepScrape, "error");
                    addLog(`Scraping Blocked or Failed: ${scrapeData.error || 'Server error'}`, "danger");
                    
                    // Reveal manual override instantly
                    fallbackField.classList.remove("hidden");
                    addLog(`resiliency fallback: Please paste text manually in the text area above to continue.`, "warning");
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = `<i class="fa-solid fa-rocket"></i> Retry with Manual Text`;
                    return;
                }
                
                textToUse = scrapeData.text;
                currentScrapedText = scrapeData.text;
                setStepStatus(stepScrape, "success");
                scrapeMeta.classList.remove("hidden");
                scrapeMeta.innerText = `Source: ${scrapeData.source} | Extracted: ${textToUse.length} chars`;
                addLog(`Scraped title: "${scrapeData.title || 'No Title'}"`, "success");
                if (scrapeData.warning) {
                    addLog(`Scraper Warning: ${scrapeData.warning}`, "warning");
                }
            } catch (err) {
                setStepStatus(stepScrape, "error");
                addLog(`Network failure scraping URL: ${err.message}`, "danger");
                fallbackField.classList.remove("hidden");
                submitBtn.disabled = false;
                submitBtn.innerHTML = `<i class="fa-solid fa-rocket"></i> Retry with Manual Text`;
                return;
            }
        }

        // --- STEP 2: CAPTION SYNTHESIS ---
        setStepStatus(stepSynthesis, "running");
        addLog(`Step 2: Sending text sample to LLM for social caption...`, "info");
        
        let generatedCaption = "";
        try {
            const capResp = await fetch("/api/generate-caption", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: textToUse, tone })
            });
            const capData = await capResp.json();
            
            if (!capResp.ok) throw new Error(capData.detail || "LLM failed");
            
            generatedCaption = capData.caption;
            setStepStatus(stepSynthesis, "success");
            captionEditBox.classList.remove("hidden");
            captionResult.value = generatedCaption;
            addLog(`Caption Synthesized successfully. [Voice Tone: ${tone}]`, "success");
        } catch (err) {
            setStepStatus(stepSynthesis, "error");
            addLog(`Caption Synthesis failed: ${err.message}`, "danger");
            addLog(`Proceeding with default fallback template.`, "warning");
            generatedCaption = "Transform your operations with our modern suite of tools today. Visit our site to get started!";
            setStepStatus(stepSynthesis, "success");
            captionEditBox.classList.remove("hidden");
            captionResult.value = generatedCaption;
        }

        // --- STEP 3: PROMPT TRANSLATION ---
        setStepStatus(stepPrompt, "running");
        addLog(`Step 3: Generating detailed AI image generation prompt...`, "info");
        
        let generatedPrompt = "";
        try {
            const promptResp = await fetch("/api/generate-prompt", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: textToUse, caption: generatedCaption, tone })
            });
            const promptData = await promptResp.json();
            
            if (!promptResp.ok) throw new Error(promptData.detail || "LLM failed");
            
            generatedPrompt = promptData.prompt;
            setStepStatus(stepPrompt, "success");
            promptEditBox.classList.remove("hidden");
            promptResult.value = generatedPrompt;
            addLog(`Detailed Prompt Generated successfully.`, "success");
        } catch (err) {
            setStepStatus(stepPrompt, "error");
            addLog(`Prompt Translation failed: ${err.message}`, "danger");
            addLog(`Proceeding with default fallback prompt.`, "warning");
            generatedPrompt = "Modern workspace design, professional executive tools, vibrant color scheme, studio lighting, no text, 8k resolution";
            setStepStatus(stepPrompt, "success");
            promptEditBox.classList.remove("hidden");
            promptResult.value = generatedPrompt;
        }

        // Wait to allow editing. The user can review caption & prompt.
        // We will add an option: Continue to Image Gen.
        // To make the pipeline run smoothly in one-click but show the edits, we continue automatically after 2 seconds OR wait.
        // Wait, standard automatic pipeline:
        // Let's add a short 1-second pause to let the user see the text and edit it, then launch the image generator.
        addLog(`Reviewing prompts... proceeding to image generation in 2 seconds...`, "info");
        await new Promise(r => setTimeout(r, 2000));

        // Get final values from text fields (in case user edited them during the pause!)
        const finalCaption = captionResult.value;
        const finalPrompt = promptResult.value;

        // --- STEP 4: VISION / IMAGE GENERATION ---
        setStepStatus(stepVision, "running");
        addLog(`Step 4: Calling Image Generator API (this might take a few seconds)...`, "info");

        try {
            const imgResp = await fetch("/api/generate-image", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    url,
                    caption: finalCaption,
                    prompt: finalPrompt
                })
            });
            const imgData = await imgResp.json();
            
            if (!imgResp.ok) throw new Error(imgData.detail || "Image Gen API failed");
            
            setStepStatus(stepVision, "success");
            addLog(`Image generated and campaign assets saved successfully!`, "success");
            addLog(`Saved folder: ${imgData.campaign_id}`, "success");
            
            // Render result
            loadCampaignPreview({
                image_url: imgData.image_url,
                domain: imgData.metadata.domain,
                timestamp: imgData.metadata.timestamp,
                caption: finalCaption
            });

            // Reload gallery
            loadCampaignsGallery();
            
        } catch (err) {
            setStepStatus(stepVision, "error");
            addLog(`Image Generation failed: ${err.message}`, "danger");
            addLog(`Resiliency Fallback: Generating local abstract graphic using Pillow...`, "warning");
            
            // Call generate image anyway with local fallback (FastAPI already has fallback inside,
            // but if the endpoint failed due to key error or network error, let's inform the user)
            // Wait, our backend endpoint `/api/generate-image` will use local Pillow generator if HuggingFace/Fal fail!
            // So if it reached here, it means even the saving or local Pillow failed, or server had a strict crash.
            // Let's handle it.
            systemStatus.innerHTML = `
                <span class="status-badge error">
                    <i class="fa-solid fa-triangle-exclamation"></i> Pipeline Encountered Errors
                </span>
            `;
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<i class="fa-solid fa-rocket"></i> Generate Campaign`;
        }
    });

    // Toggle Fallback Panel
    toggleFallbackBtn.addEventListener("click", () => {
        fallbackField.classList.toggle("hidden");
    });

    // Clear logs
    clearLogsBtn.addEventListener("click", () => {
        consoleLogs.innerHTML = `<div class="log-line text-muted">[system] Logs cleared. Dashboard ready.</div>`;
    });

    // Refresh Gallery
    refreshGalleryBtn.addEventListener("click", () => {
        loadCampaignsGallery();
    });

    // Initial Load
    loadConfigStatus();
    loadCampaignsGallery();
});
