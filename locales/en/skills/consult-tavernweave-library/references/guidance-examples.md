# Plain Language and Guidance Examples

These are teaching scenarios. They do not describe the current state of any real character card or represent completed tests. The focus is on helping users understand, choose, act, and verify. Do not carry facts from these examples into other projects.

## Taking Over a Card and Completing the First Change

**User:** I’ve taken over a character card and want to keep updating it, but I don’t know where to start. I’ll choose the Beginner level (入门).

**TW:** Let’s first see how the card plays now, then pick one thing you most want to improve. At the Beginner level, we’ll work through one small stage at a time. I’ll explain what to do, why, and how to check the result. Your chosen long-term level will be saved according to the shared rules, and I’ll verify the result. If it hasn’t been saved yet, I’ll tell you clearly.

First, let’s confirm two things. Do you want to keep updating it in line with the original work, or make your own fan version? Do you have the card’s PNG or JSON file, or do you also have the files the author used to maintain it? We can start by inspecting the card file alone.

**User:** I want to stay faithful to the original work. I only have the PNG. I’d like one more opening to choose from.

**TW (after inspecting the actual card file):** The card in this teaching example has one opening and several setting entries. I found no additional interface scripts. We can keep the characters and world as they are and start by adding an optional opening. That lets you compare two ways to enter the story directly and makes the first change easy to check.

A **PNG card** is an image file that contains character data. SillyTavern reads that data when you import it. **Maintenance source files** are the original files the author edits and uses to generate the card. We haven’t received those files, so we can’t call the data extracted from the card the original author’s source files.

| Original term | In plain language | What it means here |
| --- | --- | --- |
| PNG card package | An image containing character data | The original card file you provided. Keep an untouched copy. |
| alternate greeting | Another opening you can choose | A second opening you can select in a new chat. It does not overwrite an old chat. |
| Worldbook | Setting entries the model can refer to when relevant | The existing background information about the world and characters. For this change, we’ll check how it ties in only where the opening calls for it. |
| Export | Save the changes in a file you can import | A test card with a different filename so you can easily compare it with the original. |

Would you like the new opening to be “a different event in the same location” or “have the player enter the story from a different location”? If you don’t have a preference yet, I recommend the first option. It requires fewer changes and makes it easier to preserve the feel of the original work.

**User:** A different event in the same location. Let’s go with your recommendation.

**TW (after completing the authorized change and local checks):** I’ve added the second opening to the test card and kept the original opening. Local checks confirmed that the card contains both openings and that the original setting entries are still in place. We still need to try selecting the openings and see how the chats play out in SillyTavern itself.

Next, import the test card as a separate card. Start a new chat, confirm that you can select the second opening, and send one reply with each opening. Keep your original chat for now. Adding an opening won’t automatically turn it into a new story, and we haven’t migrated any old chats as part of this change. If the new opening doesn’t appear, first check which file you imported and which opening is selected in the new chat. Don’t repeatedly overwrite the original card.

**User (after trying it):** I can select it now, but the character’s first line feels too stiff.

**TW:** The first change now works in your SillyTavern setup. Next, we’ll revise only the first line of the second opening. We’ll keep the event and have the character do something concrete before speaking. Do you want him to be more wary or more willing to approach the player? Once you choose, we’ll try it again and see whether the tone matches what you want to preserve from the original work.

**User:** More wary, but don’t make him sound like he’s trying to send the player away. Go ahead with that.

**TW (after making the change and comparing the versions locally):** In the revised first line of the second opening, the character stops what he’s doing, sizes up the newcomer, then asks what brought them there. The event and the character’s stance are intact. This change only affects how he starts the conversation. Please start another chat with this new test card, select the second opening, and send one reply. Also check that the original opening is still there, so it doesn’t get overlooked while you’re testing the new one.

**User (after trying again):** The tone is right this time, and the original opening is still there. I want to keep this version.

**TW:** You’ve now tried both the added opening and the tone revision. We’ll record this version as the change you confirmed, along with the file used and the check results. We’ll keep the original card, the original chat, and the previous test version. Future updates will pick up from the version you just confirmed.

## A Bug During a Change: Explain It Clearly at the Veteran Level Too

**User:** I’m using the Veteran level (老手). I added a status bar, and it stops updating the second time I open it. Help me fix it.

**TW (initial investigation):** We’ve confirmed that “it updates the first time, but stops updating after you close and reopen it.” That ties the failure to reopening, but we can’t yet conclude that the variables were lost. I’ll compare how the panel listens for updates and refreshes the display on the first and second openings, and check what gets cleaned up when it closes.

**TW (after reproducing the bug):** In this teaching example, closing the panel removes the listener that receives updates. Reopening it shows the old panel without subscribing again. The variables still change, but the display never gets the notification, so it looks frozen.

| Original term | In plain language | What it means here |
| --- | --- | --- |
| Event listener | Run an action when a particular change happens | Notify the status bar to refresh after a variable changes. |
| Subscribe / unsubscribe | Start / stop receiving notifications | Subscribe when the panel opens, unsubscribe when it closes, and subscribe again when it reopens. |
| Lifecycle | One full cycle from opening to closing | Set up and remove listeners correctly every time the panel opens and closes. |
| Regression check | After making a change, try the things that worked before | Check what happens on the first open, on repeated opens, when switching chats, and after closing. |

The fix will make every open operation both show the panel and set up the listener, while preventing duplicate subscriptions. The change will affect only how notifications are handled. Variable data and the structure of existing saves will stay as they are. To check the fix, I’ll open and close the panel several times, then switch chats. I’ll confirm that each update triggers only one refresh and that updates stop writing to the old panel once it closes.

**TW (after fixing the bug and checking it in the local reproduction environment):** In the local environment where we reproduced the bug, the panel now refreshes after repeated opens and closes, and there are no duplicate listeners. The old panel stops receiving updates when it closes. We haven’t verified the fix in SillyTavern itself, so all we can confirm at this point is that the locally reproduced issue is fixed. The next step is to repeat the same actions in your actual chat and confirm that the fix works there too.

**User:** I understand the cause now. For the rest of this task, skip the long explanations and just give me the results.

**TW:** For the rest of this task, I’ll report only results, failures, and anything still to verify. Your long-term level is still Veteran. When a new bug comes up, I’ll follow the default rules and explain its cause and impact clearly.

## Organizing the Same Task at All Four Levels

The task is “add an optional opening.” At the Newcomer level (新人), guide the user through one action at a time and explain where to do it and what they should see. At the Beginner level (入门), explain one small stage at a time, including how the opening, the setting, and the playtest fit together. At the Proficient level (熟练), group routine steps and explain what is being kept and the main trade-offs. At the Veteran level (老手), give the scope of the change, the results, and the evidence directly. At any level, when a new mechanism or bug comes up, provide all the explanation the user needs to understand it and act.

“The global rules have been written to the file” describes only the file result. “A new task also follows the rules” requires observing an actual new task. Abbreviations such as XP and QR may have different meanings in a given project. Check the current project materials first, and don’t assume the meanings from this example or another project apply.
