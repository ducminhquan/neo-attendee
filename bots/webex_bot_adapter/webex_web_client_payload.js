// Runs inside Webex's own web client (web.webex.com), which the bot opens as a guest. The web client is built on the same
// SDK as webex_chromedriver_page.js and leaves it in window.webex, so once the web client has created its meeting, the
// functions of that file, which is loaded right before this one, report on it. The joining itself is left to the web client.

const WEB_CLIENT_HOST = 'web.webex.com';
const WEB_CLIENT_POLL_INTERVAL_MS = 500;
const CHAT_PANEL_TIMEOUT_MS = 10000;
const COOKIE_BANNER_TIMEOUT_MS = 60000;
const CHAT_BUTTON = 'in-meeting-chat-toggle-button';
const MICROPHONE_BUTTON = 'microphone-button';
const CAMERA_BUTTON = 'camera-button';

function webClientElement(name) {
    return document.querySelector(`[data-test="${name}"]`);
}

function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitFor(find, description, timeoutMs = CHAT_PANEL_TIMEOUT_MS) {
    for (let waitedMs = 0; waitedMs < timeoutMs; waitedMs += 100) {
        const found = find();
        if (found) return found;
        await delay(100);
    }
    throw new Error(`${description} did not appear`);
}

// ---------- Microphone and camera ----------

// Webex only says in the label whether a device is on. Returns null when it says neither.
function isDeviceOn(name) {
    const label = webClientElement(name)?.getAttribute('aria-label') ?? '';
    if (/currently (unmuted|enabled)/i.test(label)) return true;
    if (/currently (muted|disabled)/i.test(label)) return false;
    return null;
}

// The web client ignores the webdriver's mouse, but not click()
function setDevice(name, shouldBeOn) {
    if (isDeviceOn(name) === !shouldBeOn) webClientElement(name).click();
}

// ---------- Joining ----------

function nameInput() {
    return webClientElement('Name')?.shadowRoot?.querySelector('input');
}

// The fields drop the webdriver's keys, and only notice a value that is set through the prototype
function typeInto(input, value) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
    input.dispatchEvent(new InputEvent('input', { bubbles: true, composed: true }));
}

// What the page needs before the bot can ask to join
window.webexPreJoinState = () => {
    if (captchaImage()) return captchaForm().querySelectorAll('mdc-input').length > 1 ? 'incorrect_password' : 'captcha';
    if (meeting?.passwordStatus === 'REQUIRED') return 'incorrect_password';
    if (meeting && nameInput() && webClientElement('join-button')) return 'ready';
    if (webClientElement('sign-in') && !webClientElement('join-button')) return 'login_required';
    return 'loading';
};

// Returns whether the bot has asked to join. The page turns the devices on a while after it has loaded, so this is called
// until they are off and the page has accepted the name.
window.askToJoin = (botName) => {
    setDevice(MICROPHONE_BUTTON, false);
    setDevice(CAMERA_BUTTON, false);

    const input = nameInput();
    const joinButton = webClientElement('join-button');
    if (!input || !joinButton) return false;

    if (input.value !== botName) {
        typeInto(input, botName);
        return false;
    }

    if (joinButton.disabled || isDeviceOn(MICROPHONE_BUTTON) !== false || isDeviceOn(CAMERA_BUTTON) !== false) return false;
    joinButton.click();
    return true;
};

// ---------- CAPTCHA ----------

// Webex shows it before it creates the meeting, so there is nothing about it in the SDK. When the meeting also needs a
// password, the same form has a field for that.
function captchaImage() {
    return document.querySelector('form img[src*="/captchaservice/"]');
}

function captchaForm() {
    return captchaImage()?.closest('form');
}

// The address of the picture has the id: /captchaservice/v1/captchas/<id>/verificationCodeImage
window.webexCaptchaId = () => captchaImage()?.src.match(/\/captchas\/([^/?]+)/)?.[1] ?? null;

window.loadedWebexCaptchaImage = () => (captchaImage()?.complete && captchaImage().naturalWidth ? captchaImage() : null);

// Returns whether the answer has been submitted. The page needs a moment to accept what was typed.
window.enterWebexCaptcha = (answer) => {
    const input = captchaForm()?.querySelector('mdc-input')?.shadowRoot?.querySelector('input');
    const submitButton = captchaForm()?.querySelector('mdc-button[type="submit"]');
    if (!input || !submitButton) return false;

    if (input.value !== answer) {
        typeInto(input, answer);
        return false;
    }

    if (submitButton.disabled) return false;
    submitButton.click();
    return true;
};

window.replaceWebexCaptcha = () => captchaForm()?.querySelector('mdc-button[prefix-icon="refresh-regular"]')?.click();

// ---------- Chat ----------

// Unlike its other ids, a chat message identifies its sender by person. Someone who left and came back is listed twice.
function memberForPerson(personId) {
    const members = Object.values(meeting.members.membersCollection.members).filter((member) => member.participant?.person?.id === personId);
    return members.find((member) => member.isInMeeting) ?? members[0];
}

// The web client has already decrypted the message when this event fires
function handleChatActivity(event) {
    try {
        const { activity } = event.data;
        if (activity.verb !== 'post' || !activity.object?.displayName) return;

        send({
            type: 'ChatMessage',
            message_uuid: activity.id,
            participant_uuid: memberForPerson(activity.actor.id)?.id ?? activity.actor.id,
            participant_full_name: activity.actor.displayName,
            can_lazily_insert_participant: true,
            timestamp: Math.floor(Date.parse(activity.published) / 1000),
            text: activity.object.displayName,
            to_bot: (activity.target?.tags ?? []).includes('DIRECT'),
        });
    } catch (error) {
        send({ type: 'WebexChatError', step: 'receive', errorMessage: error.message });
    }
}

function visible(selector) {
    return [...document.querySelectorAll(selector)].find((element) => element.offsetParent);
}

const everyoneTab = () => visible('#everyone-tab');

async function postChatMessage(text) {
    const wasOpen = !!everyoneTab();
    if (!wasOpen) (await waitFor(() => webClientElement(CHAT_BUTTON), 'The chat button')).click();
    try {
        // The panel can open on a private conversation, and this message is for everyone
        const tab = await waitFor(everyoneTab, 'The Everyone tab');
        tab.click();
        await waitFor(() => tab.getAttribute('aria-selected') === 'true', 'The conversation with everyone');

        const composer = await waitFor(() => visible('div[contenteditable="true"][aria-label^="Write a message to"]'), 'The message field');
        composer.focus();
        getSelection().selectAllChildren(composer);
        document.execCommand('insertText', false, text);
        const sendButton = await waitFor(() => {
            const button = visible('#send-button');
            return button && !button.disabled && button;
        }, 'The send button');
        sendButton.click();
        await waitFor(() => !composer.isConnected || !composer.textContent.trim(), 'The empty message field');
    } finally {
        // The open panel would take up part of the recording
        if (!wasOpen) webClientElement(CHAT_BUTTON)?.click();
    }
}

// One message at a time, because they all go through the same field
let lastChatMessage = Promise.resolve();

window.sendWebexChatMessage = (text) => {
    lastChatMessage = lastChatMessage.then(() => postChatMessage(text)).catch((error) => send({ type: 'WebexChatError', step: 'send', errorMessage: error.message }));
    return lastChatMessage;
};

// ---------- Main ----------

// The cookie banner would stay in the recording. It only appears in some browsers.
async function rejectCookies() {
    const button = await waitFor(() => [...document.querySelectorAll('mdc-button')].find((element) => element.textContent.trim() === 'Reject'), 'The cookie banner', COOKIE_BANNER_TIMEOUT_MS);
    button.click();
}

// Webex shows every new chat message in a corner of the meeting for a while, private ones included. They must not end up in
// the recording. They stay in the page, because Webex only removes them once their animation has ended.
function hideNotifications() {
    const styles = new CSSStyleSheet();
    styles.replaceSync('.md-notification-system-wrapper { opacity: 0 !important; }');
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, styles];
}

function findMeeting() {
    return Object.values(window.webex?.meetings?.getAllMeetings?.() ?? {})[0];
}

function listenToWebClientMeeting() {
    meeting.on('DESTROY_MEETING', handleMeetingDestroyed);
    meeting.members.on('members:update', handleMembersUpdate);
    meeting.on('media:activeSpeakerChanged', handleActiveSpeakerChanged);
    meeting.on('meeting:startedSharingRemote', handleRemoteShareStarted);
    meeting.on('meeting:stoppedSharingRemote', handleRemoteShareStopped);
    // The web client plays the audio itself
    meeting.on('media:remoteAudio:created', (audioGroup) => audioGroup.getRemoteMedia().forEach(({ stream }) => captureAudioSlot(stream)));
    window.webex.internal.mercury.on('event:conversation.inmeetingchat.activity', handleChatActivity);
}

async function waitUntilJoined() {
    while (true) {
        const self = meeting.members.membersCollection.members[meeting.members.selfId];
        if (self?.isInLobby) handleSelfLobbyWaiting();
        if (self?.isInMeeting && meeting.state === 'JOINED') return;
        await delay(WEB_CLIENT_POLL_INTERVAL_MS);
    }
}

async function followWebClient() {
    while (!findMeeting()) await delay(WEB_CLIENT_POLL_INTERVAL_MS);
    // The variable of webex_chromedriver_page.js, whose functions work on it
    meeting = findMeeting();
    listenToWebClientMeeting();

    await waitUntilJoined();
    handleSelfGuestAdmitted();
    joinState.phase = 'joined';
    // The button can take more than ten seconds to appear after joining. The messages asked for until then wait for this report.
    waitFor(() => webClientElement(CHAT_BUTTON), 'The chat button', Infinity).then(() => send({ type: 'ChatStatusChange', change: 'ready_to_send' }));
    if (wantsCaptions) await startCaptions();
}

// This file is also injected into the page around the web client, which has nothing to report
if (location.host === WEB_CLIENT_HOST) {
    window.botOutputManager = new BotOutputManager({
        turnOnWebcam: () => setDevice(CAMERA_BUTTON, true),
        turnOffWebcam: () => setDevice(CAMERA_BUTTON, false),
        turnOnMic: () => setDevice(MICROPHONE_BUTTON, true),
        turnOffMic: () => setDevice(MICROPHONE_BUTTON, false),
        callOriginalGetUserMedia: false,
    });
    hideNotifications();
    rejectCookies().catch((error) => console.log(error.message));
    followWebClient().catch((error) => failJoin(error, 'web_client'));
}
