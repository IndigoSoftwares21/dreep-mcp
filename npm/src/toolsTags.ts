import { type FileArgs, resolveFile, toBlob } from "./fileInput.js";
import { safeId } from "./ids.js";
import type { ToolDeps, ToolHandlers } from "./toolTypes.js";

interface TagImageArgs extends FileArgs {
  min_confidence?: number;
}

interface MediaArgs {
  media_id: string;
}

interface SetMediaTagsArgs extends MediaArgs {
  tags: string[];
}

interface ListTagsArgs {
  query?: string;
  limit?: number;
}

interface SimilarArgs extends MediaArgs {
  limit?: number;
  min_score?: number;
}

interface SearchArgs {
  query: string;
  limit?: number;
  min_score?: number;
}

export const tagsTools = ({ client, settings }: ToolDeps): ToolHandlers => ({
  tag_image: async (args: TagImageArgs) => {
    const file = await resolveFile(settings, args);
    return client.tagImage({
      file: await toBlob(file),
      filename: file.filename,
      minConfidence: args.min_confidence,
    });
  },

  tag_media: (args: MediaArgs) => client.tagMedia({ id: safeId(args.media_id) }),

  get_media_tags: (args: MediaArgs) => client.getMediaTags({ id: safeId(args.media_id) }),

  set_media_tags: (args: SetMediaTagsArgs) =>
    client.setMediaTags({ id: safeId(args.media_id), tags: args.tags }).then((tags) => ({ tags })),

  list_tags: (args: ListTagsArgs) =>
    // The Node SDK calls the autocomplete text `search`; the wire field is `q`.
    client.listTags({ search: args.query, limit: args.limit }).then((tags) => ({ tags })),

  index_media: (args: MediaArgs) => client.indexMedia({ id: safeId(args.media_id) }),

  find_similar_media: (args: SimilarArgs) =>
    client
      .findSimilarMedia({
        id: safeId(args.media_id),
        limit: args.limit,
        minScore: args.min_score,
      })
      .then((assets) => ({ assets })),

  search_media: (args: SearchArgs) =>
    client
      .searchMedia({ query: args.query, limit: args.limit, minScore: args.min_score })
      .then((assets) => ({ assets })),
});
